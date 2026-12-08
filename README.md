# fir2pyc — FIRRTL 直连 pyc MLIR 导入器（实验）

绕过 firtool+Yosys，把 Chisel 生成的 .fir（FIRRTL 3.x/CHIRRTL）直接 lowering
成 pyc textual MLIR。动机与可行性结论见工作区 2026-11-11 会话记录。

## 状态（2026-11-11 晚三轮，BOOM trim harness 实测）

- 解析器：BoomTrimHarness.stripped.fir（344k 行 / 571 模块）**100% 解析**，
  与文本行逐关键字对账零丢失。
- **叶子模块 285 个中 281 个（98.6%）通过 pyc-opt**；余 4 个 = 裸 UInt 孤儿
  模块守卫正确拒绝（全树模式由实例点 hint 解决）。
- **关键子树模块 16/16 全过 pyc-opt**：BoomCore（53 万行）✓ CSRFile ✓ Rob ✓
  RocketALU ✓ IntToFP ✓ TageTable/TageTable_4 ✓ TLXbar_sbus ✓ TLFIFOFixer ✓
  BoomRAS ✓ MaxPeriodFibonacciLFSR_2 ✓ PTW ✓ BTBBranchPredictorBank ✓ 等。
- **★全顶层 --top BoomTrimHarness（569 模块层级）emit 1,299,489 行 MLIR
  通过 pyc-opt（pyc 方言验证器零错误）**——跨层级裸 UInt 宽度传播（自底向上
  reverse-BFS 推断 + hint 不动点）实现；pycc 解析级错误（PYC911/932/953/
  955-957）全部消除。
- **★全顶层 pycc 完整硬件管线通过**：`pycc /tmp/f2p_top.mlir --emit=none
  --logic-depth 1024` exit 0 零错误（51768 regs / 646726 state bits，
  max_depth 513/1024）——569 模块 BOOM 设计从 FIRRTL 文本到完整 pyc 优化
  管线全绿。pycc 必须用真实输出路径（`-o /dev/null` 会因 stats.json 权限误报）。
- **★★全顶层 C++ model 159MB g++ 编译 exit 0 零错误**（`--emit=cpp
  --no-state-opt` + `-ftemplate-depth=4096`）——FIRRTL→fir2pyc→pyc MLIR→
  pycc→**可编译 C++** 完整链路历史性打通（需编译器侧 CppEmitter 修复：
  叶模块 eval_comb_pass 第二遍收敛 + 保留名/类型名遮蔽守卫）。
- **★全顶层 Verilog 产物**：`pycc --emit=verilog --logic-depth 1024` →
  top.v 58MB / 571 modules / 零错误。
- **等价对拍（cycle-accurate）**：`python3 -m src.fir2pyc.cli check <fir>
  --module M [--cycles N] [--seed S]`——evalfir golden vs pycc C++ 逐拍逐叶
  对比。已修复七个重大语义 bug（全部由对拍器驱动发现）：①寄存器 hold 语义
  （en=OR(conds)）；②id() 悬空记忆化（动态 subaccess 读树退化）；③asSInt
  扩展符号；④connect 顺序语义（first-wins→**last-wins**）；⑤propagate_bits
  宽度膨胀（bits() 约束加宽显式声明 decl→shl 截断回绕）；⑥evalfir cvt 无符号
  重解释；⑦wire 根 bulk connect flipped 深叶正向驱动（组合环）。MATCH 面
  **★285/285 叶模块 100% 等价验证通过**（四轮扫面：sweep1 42 + sweep2 99 +
  sweep3 60 + sweep4 96；最后两个例外也已修复——MemExeUnit_1 双根因清零
  （evalfir mux SInt 符号 pad + pycc 运行时 sext<65,64> bug 绕过）、
  BoomIOMSHR state-optimize greedy 收敛修复）。累计 14 个重大语义/工具 bug
  由对拍驱动修复 + 4 个 pycc 编译器缺陷。见 docs/eqcheck_sweep4.md。
- pycc 编译器侧修复（pyCircuit-dev 工作树，未提交）：SLPPackWiresPass
  maxIterations 10→100 + 失败时 emitError（静默失败已消除）；中断合并
  （retime-uncapped→dev）已解冲突可构建。

## RocketChip 支持与实测（2026-11-12）

FIRRTL 1.x 兼容层已落地（parser）：`<=`/`<-` 连接、`is invalid`、
`reg ... with :` reset 块、printf/assert 跳过、`UInt<W>("h..")` 字面量、
字面量下标折叠、数字 bundle 字段名（.0 / { 0 : ... }）、关键字撞名线
（reg/write/invalidate 作标识符）、裸宽 reg init 宽度下界入 LB 约束。

RocketChip DefaultConfig（freechips.rocketchip.system，FIRRTL 1.1.0，
628 模块 / 15.8 万语句）实测：
- 解析 100%；
- 叶子 **219/220（99.5%）** 过 pyc-opt（唯一失败 = OptimizationBarrier_42
  孤儿裸 UInt 守卫拒绝，与 BOOM 同族）；
- **全顶层 TestHarness 58.6 万行 MLIR 过 pyc-opt + pycc 完整管线零错误**
 （--logic-depth 1024，29054 regs / 378575 bits，3 个 stub 模块）；
- 等价对拍抽样 **11 PASS / 2 FAIL**（CSRFile：`reset=>(reset,lit)` 状态族
  + iotime/bp.control 反向差异；DMIToTL：cycle-0 resp.valid 组合族——
  均记录待查）；
- BOOM 全量回归零影响（281/285 + LFSR_2/BoomRAS/CSRFile/DecodeUnit
  check 全 PASS）。

### 2026-12-08 复测：TestHarness.stripped.fir（FIRRTL 3.3.0，565 模块）

输入 `/home/zhangzijie/rocket-chip/generated-fir/TestHarness.stripped.fir`，
产物在 `rocket/`。上面 11-12 的数字来自旧输入（FIRRTL 1.1.0、静默降级
时期，含 3 个 stub），不能作为当前依据。

- **整核 emit 干净通过**（默认拒绝降级，未加 `--allow-stubbed-mems`）：
  `rocket/TestHarness.mlir` 362,494 行 / 565 `func.func`，**0 个桩**。
  note：`approx_clock=450`、`approx_reset=48`、`real_mem=1`，与 BOOM 整核
  同类（单时钟聚合器的 `clockish drivers -> pyc_rst` 近似），无新增类别。
- **181/181 叶模块等价对拍 MATCH**（`tools/eqsweep.py`，cycles=20，seed=1；
  `rocket/eqsweep/results.tsv`），0 pycc-error、0 timeout。
- 过程中暴露并修复 1 个 lowerer 缺陷（`docs/fix_20261207.md` §10）：顶层
  `connect` 带动态 LHS 下标时守卫与 `None` 的 when 条件做 `and`，整个模块
  emit 失败（`TLDebugModuleInner`）。11 月该模块是被**静默**替换成常量 0
  桩的 3 个之一。回归测试 `tests/test_top_level_dyn_lhs.py`。

## 性能对比：fir2pyc vs Chisel 直出（-O3，Rocket DefaultConfig，2026-11-13）

| 路径 | cycles/s (-O3) | 口径 |
|---|---|---|
| **Chisel FIRRTL → Verilog → Verilator** | **119,644** | 全设计（CPU 执行 boot ROM，29k regs） |
| **fir2pyc → pycc C++** | **52,272** | 全设计（29,047 regs 全求值，空激励） |
| fir2pyc → pycc Verilog → Verilator | *空壳* | SimDTM extmodule 常量 stub→iosuccess 折叠→全设计 DCE；需 pyc.ext_module 黑盒 |
| ESSENT C++（参照，-O3） | 2039 Dhrystones/s | 全系统 dhrystone（471,043 cycles） |

- Chisel→Verilator 是**真实工作负载**（CPU 执行指令）；fir2pyc C++ 是空激励（每周期全树求值但无状态翻转）。前者 2.3× 于后者。
- BOOM trim 全顶层 C++ -O3：**226,163 cycles/s**（15.0× vs -O0）。
- 空壳根因：SimDTM 是 extmodule 测试桥（debug 口↔fesvr DTM），fir2pyc stub 为常量→消费者折叠→Verilator 全设计 DCE；C++ 后端不做 DCE（每周期全树求值），数字仍有效。修复需 pyc.ext_module 黑盒支持（上游 PR#12 方向）。

## 通用性审计与性能基线（2026-11-12）

**通用性**（docs/generality_audit.md，riscv-mini 第三设计实证）：按模块名的行为特判
为 **0**（TageTable 等命中全部是 env 门控调试钩子/注释）；第三设计 riscv-mini 零适配
parse/emit/pyc-opt 全过（全顶层 93,596 行）；审计发现并修复 1 个真实语义 bug
（SInt mux 扩宽 zext→sext，riscv-mini ImmGenWire 暴露）。3 处设计调参默认值已记录
（ORPHAN_FB 无条件开、wire 排序 4000 叶上限、byte_mem 单写口）。

**性能基线**（空激励周期口径，-O0，docs/perf_baseline.md）：

| 设计 | 路径 | 吞吐 |
|---|---|---|
| BOOM trim 全顶层 | fir2pyc → pycc C++ | 15053.6 cycles/s |
| Rocket DefaultConfig 全顶层 | fir2pyc → pycc C++（真实 byte_mem） | 3029.6 cycles/s |
| Rocket 叶模块 | DecodeUnit / CSRFile / FetchBuffer | 84.1万 / 22.4万 / 7.85万 cycles/s |
| Rocket 全系统 dhrystone | ESSENT C++（参照，同机同负载） | 2039 Dhrystones/s，471043 cycles |
| Rocket 全顶层 | fir2pyc → pycc Verilog → **Verilator** (-O2) | 23.8M–32.5M cycles/s（空激励，change-driven eval 几乎零工作；同口径 C++ 3029——差距=pyc C++ 每拍固定扫描开销 vs Verilator 全变化门控） |

Verilator 路径注意：pycc VerilogEmitter 未做 Verilog 关键字保留名处理（实例名
`reg` 非法），当前用 sed 后处理 `(\w+) reg (` → ` reg_inst (` 绕过（7 处）；
上游应将 CppEmitter 的 isReservedCppMemberName 同款守卫加到 VerilogEmitter。

注：fir2pyc C++ 的全系统 dhrystone 需 SimDTM（extmodule 测试桥）黑盒化——当前 stub
为常量，需 pyc.ext_module 支持（上游 PR#12 方向）。Chisel 直出 Verilog→Verilator 基线
需 sbt/firrtl 工具链（本机未装）。

## 用法

```bash
cd fir2pyc
# 解析统计
python3 -m src.fir2pyc.cli parse <file.fir>
# 单模块发射 + 工具链验证
python3 -m src.fir2pyc.cli emit <file.fir> --module <Mod> -o out.mlir
pyc-opt out.mlir -o /dev/null
# 全电路（层级 instance，自底向上推断）
#   默认：任何存储器/模块降级为 stub 即拒绝并 exit 1
#   --allow-stubbed-mems  放行（降级对象读恒 0）
#   --stub-oversized-mems 显式把 >1024 深的存储器整体置 0
python3 -m src.fir2pyc.cli emit <file.fir> --top <Top> [-o top.mlir]
# 批量叶子模块 emit+pyc-opt
python3 tools/masstest.py <file.fir>
```

pycc 工具链：`pyCircuit-dev/.pycircuit_out/toolchain/install/bin/{pycc,pyc-opt}`。
发射契约：`docs/pyc_emit_contract.md`（631 行，全部实测）。

## 架构

- `src/fir2pyc/fir_parser.py` — FIRRTL 3.3.0 文本解析器（行式 + 缩进块）
- `src/fir2pyc/lower.py` — lowering 引擎：
  - 类型拍平（flip XOR）+ 聚合/向量/bundle 展开
  - last-connect-wins 折叠 + 双向聚合 connect（FIRRTL 3 flipped 成员反向）
  - 30 种原语映射（含有符号/无符号选择、动态移位、popc 等）
  - 跨层级裸 UInt 宽度推断（自底向上 + hint 不动点 + 孤儿兜底）
  - 层级 instance（pyc.Instance）+ 内存寄存器堆降级
  - v2p 复位 tie-off 约定（%pyc_rst/%pyc_clk tie-off）
- `src/fir2pyc/evalfir.py` — 周期级参考求值器（对拍 golden）
- `tools/masstest.py` — 批量 emit+pyc-opt

## 已知边界（v1）

- evalfir 等价对拍只覆盖叶子模块：含 `Inst` / `MemDecl` 的模块（BOOM 的
  `BoomMSHR`、`BoomDuplicatedDataArray`、`L1MetadataArray` 等 5 个）从未对拍，
  `check` 报 `golden setup failed`（exit 3），既未通过也未失败。
  见 [docs/fix_20261207.md](docs/fix_20261207.md) §6。
- evalfir 曾对 flip 端口 bundle 的 bulk connect 不建反向驱动（2026-12-07 修复）：
  TileLink `autoanon`、Arbiter 的 `connect out[0].a, ports_*[0]`、Rocket
  `connect io.mem, io.requestor[0]` 这四种形态下 golden 恒给 0，与 C++ 模型失配
  （firtool 仲裁确认 C++ 侧正确）。修复后 285 叶子全量重跑 **285/285 MATCH**；
  批量工具 `tools/eqsweep.py`，回归 `tests/test_evalfir_flip_ports.py`。
  见 [docs/fix_20261207.md](docs/fix_20261207.md) §8–9。
- byte_mem 只有一个写口：深度 >1024 且有 ≥2 个写口（或组合读写环）的
  存储器无法映射。`emit` 现在**默认拒绝**（exit 1、不写文件、逐条报出），
  `--allow-stubbed-mems` 才降级为读 0；模块 emit 失败的常量 0 回退同样纳入。
  BOOM 整核在新默认下 emit 成功，零降级。
  见 [docs/fix_20261207.md](docs/fix_20261207.md) §7。
- >1024 深度 SRAM 走 `pyc.byte_mem`（2026-12-07 修复了地址未按字节缩放、
  写 strobe 只覆盖低字节两个缺陷，见 `tests/test_byte_mem.py`）；
  `--stub-oversized-mems` 可整体置 0。
- 跨模块裸 UInt 宽度同步（CSRFile 实例 io.mcontext 在 BoomCore 中 i-1）
  需全局 InferWidths pass
- `cli check` 依赖 pycc 构建：`$PYCC` / `$PYCIRCUIT_ROOT` 指定的版本；
  11-23 构建在 `BoomIOMSHR` 上仍 `pass pipeline failed`，11-02 构建通过。
