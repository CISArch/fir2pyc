# fir2pyc 通用性审计（design-specific 硬编码 vs. 通用性）

> 本文审计的是已删除的文本前端（fir_parser.py），保留作历史记录。

日期：2026-11-12 · 范围：`src/fir2pyc/{fir_parser,lower,evalfir,eqcheck,cli}.py`、`tools/masstest.py`
方法：全量通读 + 名称/常量 grep 逐条分类 + 第三设计（riscv-mini Tile.fir）实测。
性质：只读审计，未改动任何源文件（验证补丁在 /tmp 副本上完成，见 §5）。

## 结论（TL;DR）

1. **无任何按模块名的行为特判**（category iii 按名称 = 0 条）。所有按名称的命中都是
   env 门控的调试钩子或注释。核心语义按结构（宽度/条件）分流。
2. 但存在 **3 处按结构的设计调参默认值**，在第三设计上行为不保守：
   `lower_circuit` 无条件 `ORPHAN_FB=True`（CLI 旗标失效）、`_wire_dep_order`
   的 4000 叶阈值（大模块跳过正确性排序）、byte_mem 单写口限制（深内存多写口
   静默 stub 化）。
3. **实测第三设计（riscv-mini）发现 1 个真实语义 bug**：SInt mux 结果扩宽时
   零扩展（`lower.py:2352`），BOOM 285/285 与 Rocket 抽样均未覆盖到该模式；
   单行修复已在对拍中验证（ImmGenWire FAIL→PASS，Rocket 6 叶 + riscv-mini
   CSR/Control 无回归）。
4. 解析/emit/pyc-opt 对 riscv-mini **12/12 模块全过**（含全顶层 93,596 行）；
   对拍 5 个可检叶中 4 PASS、1 FAIL（即上述 bug）。

---

## 1. 命中清单（hit inventory）

分类：**(i)** env 门控调试钩子 · **(ii)** 注释/docstring · **(iii)** 行为特判（BUG）·
**(h)** 通用启发式（结构键控）· **(w)** 针对上游缺陷的结构键控 workaround ·
**(p)** 机器路径/环境默认值 · **(c)** 代码整洁度问题。

| 位置 | 内容 | 分类 | 说明 |
|---|---|---|---|
| lower.py:588 | `F2P_TRACE and mod.name == 'TageTable'` | (i) | PBITS 宽度传播 trace；**按 BOOM 模块名过滤** |
| lower.py:598 | `F2P_DEBUG and mod.name == 'TageTable'` | (i) | propagate 栈 trace；按名过滤 |
| lower.py:705 | `F2P_DEBUG and mod.name == 'TageTable'` | (i) | 约束 dump，内部再按信号名 `'_tag_T_3'` 过滤（BOOM 信号名） |
| lower.py:759-766 | `F2P_DEBUG and mod.name == 'TageTable'` | (i) | LB dump；过滤 `'tag'/'ghist'/'update'` 并硬编码 `'_tag_T','_tag_T_1','_tag_T_2','_tag_T_3','tag_history','tag_history_1','update_tag'`（全部 BOOM TageTable 信号名） |
| lower.py:1883 | `F2P_TRACE`（无过滤） | (i) | CLKV 时钟类解析 trace，通用 |
| lower.py:1967 | `F2P_TRACE`（无过滤） | (i) | 零宽/孤儿叶 fold trace，通用 |
| lower.py:2019 | `F2P_TRACE`（无过滤） | (i) | resolve 宽度≤0 trace，通用 |
| lower.py:1404 | `# CSRFile reg_misa losing its reset value...` | (ii) | 注释：解释 en=0 空驱动寄存器 hold 语义的动机 |
| lower.py:1524 | `# (DecodeUnit: uop.* imm cone read cs.imm_sel ...)` | (ii) | 注释：解释 wire 依赖排序的正确性动机 |
| lower.py:652-653, evalfir.py:600-603 | `DivSqrtRawFN_small ... bug` | (ii) | 注释：cvt 无符号零扩展、bits 约束不回写显式宽度的回归出处 |
| fir_parser.py:4 | docstring "verified against the BOOM trim harness" | (ii) | 文档性 |
| lower.py:56 | `MAX_WIDTH = 16384` | (h) | dshl 宽度 sanity 上限；超出显式报错（不静默） |
| lower.py:58 + cli.py:118 | `MAX_BANK_DEPTH = 1024` / `--mem-reg-bank-cap 1024` | (h→真问题) | ≤cap 深度走 reg-bank（多写口正确）；>cap 走 byte_mem（**单写口限制**，见 §2.3） |
| lower.py:267, 2632 | `dshl` 移位量宽度 `min(bwidth, 12)` 截断 | (h) | 宽度计算钳制；evalfir 不钳 → 极端设计两侧口径不一致（见 §4） |
| lower.py:1609 | `if len(wire_keys) <= 4000:` 才做拓扑排序 | (h→真问题) | 大模块跳过 wire 依赖排序（见 §2.2） |
| lower.py:2779-2780 | `global ORPHAN_FB; ORPHAN_FB = True` | (h→真问题) | 全电路 emit 无条件孤儿宽度=1（见 §2.1） |
| lower.py:1330-1331 | `_emit_wires` 中 width<1 硬置 1 | (h) | "no i-1/i0 emission"；与 ORPHAN_FB 叠加后孤儿叶永不报错 |
| lower.py:1469 | `params.get("DEFAULT", "0")` extmodule 输出置常量 | (h) | 按**参数名** `DEFAULT`（rocket-chip plusarg 约定）；无该参则输出恒 0，`extmod_inst` 计数+note |
| lower.py:2680-2702 | `sext` 且 `from_w % 64 == 0` 时改走 extract+concat | (w) | **结构键控**（宽度%64），绕过 pycc C++ `sext<Out,In>` 低字 clobber 缺陷；非名称键控 ✓ |
| lower.py:1943-1955 | 常量 >64 位拆 concat | (w) | 结构键控（值宽度），pyc.constant 解析器崩溃规避 ✓ |
| lower.py:2822-2889 | emit 失败 → 常量 0 stub（note 记录） | (w) | 结构键控（任意 LowerError）；见 §2.4 |
| lower.py:2077-2079 | `_chain_has_dyn` return 后不可达死代码 | (c) | 无害残留 |
| lower.py:2890+2893-2895 | `stats_total` 两轮累加重复计数 ×2 | (c) | 仅统计上报翻倍 |
| cli.py:14,27 | 512 MiB 大栈线程 + recursionlimit 300000 | (h) | 通用深递归防护 ✓ |
| cli.py:133-136 | `--logic-depth 1024`（pycc 透传） | (h) | 通用（扁平 mux/decode 链深度），文档写明动机 ✓ |
| eqcheck.py:41-42 | `DEFAULT_PYCC = /home/lidongzhe/.../pyCircuit-dev/...` | (p) | 机器特定默认路径，`PYCC` 环境变量可覆盖 |
| masstest.py:35-38 | `PYC` 同上默认 | (p) | 同上，`PYC` 可覆盖 |

grep 覆盖的名称（`Boom/TageTable/CSRFile/Rocket/Rename/PredRename/DecodeUnit/TLXbar/CLINT/AXI4/TilePRCI/ExampleRocket/TestHarness/DefaultConfig/LFSR/BoomRAS/FPU` 等，词边界精确匹配）：除上表所列外**零命中**。

## 2. 真阳性清单（实际影响任意设计的行为）

### 2.1 `lower_circuit` 无条件 `ORPHAN_FB = True`（最重的策略问题）
- lower.py:2779-2780：全电路 emit 路径把模块级旗标强制置 True，注释称
  "sound zero-extend"；但 `--orphan-fallback` 的 CLI 帮助写 **"(unsound)"**，
  且 `lower_circuit(orphan_width_fallback=...)` 形参**从未被读取**（死参数）。
- 后果：跨层级裸 UInt 推断（16 轮 fixpoint + 4 轮 hint 传播）仍解不出的宽度
  被**静默置 1**（`default_unresolved_widths`，lower.py:2813-2815 无条件调用）。
  BOOM/Rocket 上推断几乎全覆盖、余量无害；第三设计若裸宽度依赖更深/更长的
  传播链（hint 链 4 轮为界，层级 >4 的逐层新证据不收敛），会得到**错误的 1 位
  信号**而非报错。孤儿宽度默认行为对任意设计不保守。
- 另：`ORPHAN_FB` 是进程级全局，一次 `lower_circuit` 之后同进程内所有后续
  单模块 emit 也被污染。

### 2.2 `_wire_dep_order` 的 4000 叶阈值（正确性让位于性能）
- lower.py:1609：wire 叶 >4000 时跳过拓扑排序、维持注册序。排序本身的动机是
  **正确性**（lower.py:1515-1527 注释：pycc 对叶模块 fuse-comb 成环时按 IR
  行序求值，consumer-before-producer 会采样到 stale wire 值——DecodeUnit 案例）。
- 注释称"巨型层级模块 comb 分段不同、注册序无妨"，但该断言依赖 pycc 当前
  的分段行为，且 BOOM 最大的可对拍叶恰好 <4000。一个 wire 叶 >4000 的**叶
  模块**（大 PLA/大译码器，第三设计完全可能）会退回未排序路径，潜在错值
  且只有 eqcheck 能发现。
- 设计调参默认值，正确性风险未在 note 中计数。

### 2.3 byte_mem 单写口限制：深内存多写口静默 stub → **[已解决，2026-12-10]**
- 历史现象（2026-11-12）：同一字段 >1 写口 → `_RealMemCycle` → 静默 `reads tied 0, writes dropped`。
- **当前状态**：2026-12-10 已迁移至 `pyc.async_mem_nm`（支持 N 读口 × M 写口，读口上限 64；`pyc.byte_mem` 已在上游删除），多写口与读写同址均正常映射；唯一无法映射情形（读口 >64）默认拒绝 emit（exit 1），不再静默降级。

### 2.4 emit 失败 stub 回退：管道连续性 > 显式失败 → **[已解决，2026-12-07]**
- 历史现象（2026-11-12）：任一模块 emit 抛 LowerError → 静默替换为常量 0 stub、退出码 0。
- **当前状态**：`lower_circuit(allow_stubbed_mems=False)` 默认拒绝任何降级对象（包括存储器 stub 与模块 `emit_error` stub），打印清单并以 exit 1 失败、不写输出文件；仅显式传 `--allow-stubbed-mems` 时才放行。见 [fix_20261207.md](fix_20261207.md) §7。

### 2.5 【实测发现的语义 bug】SInt mux 结果扩宽零扩展（lower.py:2352）
- 代码：`return self._extend(ssa, otw, False, w, signed)` —— mux 结果恒按
  **无符号**扩展。当 mux 臂为 SInt 且随后被更宽的 mux 臂（如 SInt<32>）扩宽时，
  `_extend(..., from_s=False)` 发出 `zext`，FIRRTL 语义应为 `sext`
  （CIRCT MuxPad：结果 SInt 时按符号扩展）。
- 触发模式（riscv-mini ImmGen）：`mux(sel, SInt<32> Uimm, SInt<12> 链)`，
  负立即数被零扩展进 32 位 → `golden=0xfffffc38 vs cpp=0x00000c38`。
  BOOM 285/285、Rocket 抽样均未命中该模式——**两设计对拍通过≠语义正确**，
  是本次审计"过拟合"最直接的实证。
- 修复**已进仓库**（2026-12-13 核实：`lower.py` `_resolve_prim` 的 mux 分支现为
  `self._extend(ssa, otw, ot.kind == "sint", w, signed)`）。当初的验证是在 `/tmp`
  补丁副本上做的：Mini3 复现 FAIL→PASS、ImmGenWire FAIL→PASS、riscv-mini
  CSR/Control PASS、Rocket 6 叶 PASS（零回归）。**riscv-mini 复现件不在仓库里**，
  仓库也没有针对这一行的回归测试——需要补。

## 3. 上游缺陷 workaround 核验（任务 §c）

| workaround | 键控方式 | 结论 |
|---|---|---|
| `sext<64 倍数>` 绕过（lower.py:2680-2702） | `from_s and from_w % 64 == 0`（**纯宽度结构**） | ✓ 非名称键控；README 记为 pycc `sext<65,64>` 运行时缺陷 |
| 常量 >64 位 concat 拆分（lower.py:1943） | 值位宽 | ✓ 结构键控 |
| emit 失败 stub（lower.py:2822） | 任意 LowerError | ✓ 结构键控（策略问题见 §2.4） |
| F2P_TRACE/F2P_DEBUG 钩子 | 7 处中 **4 处按 `mod.name=='TageTable'` 过滤**（588/598/705/759），3 处通用（1883/1967/2019） | 调试专用；在第三设计上 `F2P_DEBUG` 对这 4 处**无输出**（含 707 行 `'_tag_T_3'`、762-766 行 tag/ghist/update 信号名过滤）。**已于 2026-12-11 全部删除**：7 处连同函数内的 `import os`/`import traceback` 一起移除，`propagate_bits` 被 hooks 截断的 docstring 恢复完整。删除后单元测试 57/57 通过。 |

## 4. FIRRTL 特性覆盖缺口（第三个设计会撞上的）

解析层（fir_parser.py，缺项全部**显式报错**，无静默降级 ✓）：
- `attach` / Analog 连线：不支持（"unknown primop 'attach'"）→ 含模拟连线的
  设计直接失败。
- 新式 `mem` 块语句（LowerCHIRRTL 之后的 FIRRTL，如 `boom.low.fir` 那类）：
  只支持 CHIRRTL `cmem/smem/mport`；Chisel 直出 .fir 无碍，跑过 firtool 的
  low-FIRRTL 不行。
- Probe/RWProbe：类型解析为不透明标量，`define`/probe 读写不支持（BOOM 实测
  零 Probe 语句；Chisel6 probe-heavy 设计会撞）。
- `printf/stop/assert/assume/cover`：**静默跳过**（fir_parser.py:668-669,
  858-861）→ 断言语义丢失，eqcheck 只比对输出端口，仿真可观测性（printf）
  不可用；对正确性无影响但降低可信度。
- `public module`（新 spec）、tokenizer 字符串转义 `\"`：不支持（小项）。
- primop 白名单含 `asFixedPoint/asInterval/precise`（fir_parser.py:385-391），
  但 lower `_prim_type` 对它们 `unknown primop` 显式拒绝 → **FixedPoint 设计
  明确不支持**（诚实失败）。

Lowering 层：
- `readwrite/irread/iread` mport：parser 接受，读路径 raise（lower.py:1811,
  2335）→ 全电路模式退化为 §2.4 stub。Chisel 常规发射为 infer/read/write，
  但 readwriter 存在于 CHIRRTL 语义中。
- 时钟：所有 reg/内存绑到**主时钟**（第一个 clock 端口）；非直通 clockish
  驱动、`asClock(data)`、多时钟域全部近似为 primary（approx_clock 计数）。
  eqcheck 驱动只翻转第一个时钟（eqcheck.py:334-335）→ 多时钟设计对拍无意义。
- `asUInt(clock)` / `asSInt(reset)` 显式拒绝（lower.py:2417, 2423）。
- mem port 上的动态 subaccess 读：拒绝（dyn_read_err，lower.py:2108-2113）。
- 聚合值 prim（mux 以外部）在叶路径下：拒绝（"cannot take path of primop"）。
- 宽度推断：三个有界 fixpoint（模块内 16 轮、evalfir 16 轮、层级 hint 4 轮）
  + 孤儿置 1（§2.1）；`dshl` 移位量宽度按 12 位钳制（lower.py:267/2632）而
  evalfir 不钳——移位量 ≥13 位的极端设计两侧宽度口径不一致（对拍潜在假阳/假阴）。
- extmodule：无外部 Verilog 集成（与 verilog2pyc 不同，无 Yosys 路径）；
  输出=DEFAULT 参数/0。参数按**名字** `DEFAULT`（rocket-chip plusarg 约定）
  ——通用化程度：对含行为宏（RAM 模型等）的第三设计功能错误，但有计数。
- `_lhs_leaf_list` 捕获一切 `_leaf_kind` LowerError 归为 "rev"（lower.py:
  1032-1036, 1083-1088）：驱动 module input port / instance output 的非法
  连接被**静默丢弃**而非报错（诊断性问题；本次 malformed 复现中实测确认）。

evalfir（golden）层：
- 叶模块 only（inst/mem 即拒，eqcheck 无法对拍层级/存储模块）。
- `asClock/asAsyncReset/asFixedPoint/asInterval/validif/precise` 无实现
  （eval_prim 尾部 raise）；lower 支持 `validif` 而 golden 不支持 → 含
  validif 的 1.x 设计对拍直接 golden 侧失败。
- 聚合值 prim 仅 mux（op_path_ok）。

## 5. 第三设计实测（riscv-mini，papers/2020-essent .../generated-src/Tile.fir）

FIRRTL 1.x 风格（无版本头、`<=` 连接）、12 模块 / 2219 语句 / 2970 行：

| 阶段 | 结果 |
|---|---|
| `parse` | **OK**：12 模块全部解析，2219 语句 |
| `emit --module M` + `pyc-opt` | **12/12 PASS**：RegFile 465 行、CSR 871、Control 897、Datapath 1,995、Cache/Cache_1 45,247（mem reg-bank 展开）、Core 2,899、**全顶层 Tile 93,596 行全过** |
| `check`（对拍，20 拍） | AluArea **PASS**、BrCondArea **PASS**、CSR **PASS**（cycle1 起）、Control **PASS**、**ImmGenWire FAIL**（§2.5 bug）；RegFile/Cache 含 mem、Datapath/Core/MemArbiter 含 inst → golden 叶限不可检 |

ImmGenWire 失败最小化为 30 行复现（/tmp/f2p_repro/mini3.fir 模式）：
`%v25 = pyc.zext %v24 : i12 -> i32`（应为 sext）。单行修复验证：
ImmGenWire/复现 FAIL→PASS；CSR/Control（riscv-mini）与 Rocket 6 个叶模块
（IntXbar、NonSyncResetSynchronizer×2、SimpleClockGroupSource、
ClockGroupAggregator、ClockGroup）补丁后全 PASS，零回归。
（上述修复已于后续合入 `src/fir2pyc/lower.py:2880`，但仓库中尚未补写对应的单元测试。）

**总体判定（2026-12-13 更新）**：结构与解析层通用性良好（第三设计零适配全过 emit/opt）；原审计指出的 1 个语义 bug（§2.5）与 2 处静默降级问题（§2.3/§2.4）以及调试钩子硬编码均已修复；剩余 2 处设计调参默认值（§2.1 `ORPHAN_FB`、§2.2 `_wire_dep_order` 4000 叶阈值）与 FIRRTL 特性覆盖缺口（attach/analog、新式 mem、probe、多时钟、readwrite 口、FixedPoint）仍开放。

## 6. 泛化建议（按收益/风险排序，含 2026-12-13 处置状态）

1. **[已合入，缺回归单测]** 修 `lower.py` mux 结果按 `ot.kind=="sint"` 扩展（现位于 `lower.py:2880`；建议在 `tests/` 补写针对该路径的单测）。
2. **[开放] ORPHAN_FB 语义修正**：让 `orphan_width_fallback`
   形参真正生效；全电路模式默认改为"孤儿宽度>0 个 → 显式失败（或至少
   note 汇总 + 非零告警退出）"，置 1 降级保留为显式 `--orphan-fallback`。
   同步修正 CLI 帮助与代码注释互相矛盾的 "sound/unsound" 表述。
3. **[开放] wire 排序阈值改为"计数的近似"**：>4000 时仍排序但改用
   增量/缓存策略，或至少 note("dep_order_skipped") 计数暴露风险；文档写明
   大叶模块可能需要手动分段验证。
4. **[已解决，2026-12-10] 存储器多写口**：已迁至 `pyc.async_mem_nm`（N×M 端口），不可映射情形默认拒绝（exit 1）。
5. **[已解决，2026-12-07] emit 失败 stub 聚合上报**：默认 `allow_stubbed_mems=False`，有 stub 即汇总并 exit 1。
6. **[已解决，2026-12-11] 调试钩子去名化**：7 处 `F2P_TRACE`/`F2P_DEBUG` 钩子已全部删除。
7. **[开放] dshl 口径统一**：evalfir 与 lower 用同一移位量宽度钳制（或都不钳、
   超 MAX_WIDTH 显式报错），消除 golden/model 宽度口径分叉。
8. **[开放] FIRRTL 覆盖路线**（按第三设计出现概率排序）：`readwrite` mport 读、
   新式 `mem` 块语句、多时钟（至少"每 reg 绑自己的 clock"而非 primary）、
   attach/analog（显式拒绝亦可，但需在文档列明）、evalfir 补 `validif`。
9. **[已解决]** stats 双计与 `eqcheck` 默认工具链路径解析均已于 2026-12-07 修复（见 [fix_20261207.md](fix_20261207.md) §2、§7）。
