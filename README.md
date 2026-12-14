# fir2pyc — FIRRTL 直连 pyc MLIR 导入器

绕过 firtool+Yosys，把 Chisel 生成的 `.fir`（FIRRTL 3.x/CHIRRTL，及 FIRRTL 1.x 兼容）直接 lowering 成 pyc textual MLIR，再交由 `pycc` 生成 C++ 仿真模型或 Verilog。

## 当前状态（2026-12-13）

工具链：`pyCircuit` 分支 `merge/dev-into-fir2pyc` @ `411051f`（`$PYCIRCUIT_ROOT/.pycircuit_out/toolchain/install/bin/pycc`，12-10 构建）；大存储器统一映射到 `pyc.async_mem_nm`（`pyc.byte_mem` 已在上游 `4cf5d0f` 删除），C++ 驱动采用 `eval()` / `tick_sample()` / `tick_commit()`（旧 `comb()`/`tick()`/`commit()` 已在上游 `5e3848f` 移除）。

**产物来源**：`rocket/` 与 `BOOM/` 下的 MLIR、C++ 模型、测试台全部由 `fir2pyc emit` → `pycc --emit=cpp` 直接得到，**没有经过 firtool / Verilator**（全树扫描仅命中 `rocket/minimal/ref*/Top.sv` 两个 firtool 最小参考件）。2026-12-13 起工作区内不再有其它路线的 Rocket/BOOM 产物：v2p（`verilog2pyc`）路线及两套旧一代 `generated-fir2pyc/` 产物已删除，只保留 fir2pyc 输入 `pyCircuit/designs/Boom-pyc/generated-fir/*.fir`。详见 [docs/artifact_provenance.md](docs/artifact_provenance.md)。

| 验证项 | RocketChip (`TestHarness.fir`, 565 模块) | BOOM (`BoomTrimHarness.fir`, 571 模块) | 证据路径 |
|---|---|---|---|
| 整核 emit（默认拒绝降级） | **通过，0 桩**（362,510 行 / 565 `func.func`，`8 pyc.async_mem_nm`；12-10 产物） | **通过，0 桩**（1,645,172 行 / 571 `func.func`，`8 pyc.async_mem_nm`；12-11 重生成） | `rocket/soc/TestHarness.mlir`、`rocket/soc/emit.log`、`BOOM/BoomTrimHarness.mlir`、`BOOM/emit_20261211.log` |
| 普通叶子对拍（`--vs evalfir`，200 拍，seed=7） | **181 / 181 MATCH**（0 失败；含 41 个 0 输出叶模块） | **285 / 285 MATCH**（0 失败；含 44 个 0 输出叶模块） | `rocket/eqsweep_20261211/results.tsv`、`BOOM/eqsweep_20261211/results.tsv` |
| 含存储器叶子对拍（`--vs reg-bank`，400 拍，seed=7） | **107 / 108 MATCH**（0 MISMATCH；仅 `AXI4RAM` 2 Gbit 不可建参照，`exit-15`） | **101 / 102 MATCH**（0 MISMATCH；批量扫描 96 MATCH + 5 个超时模块单独复跑全 MATCH：`TageTable_2`、`BIMBranchPredictorBank`、`BranchKillableQueue`、`BranchKillableQueue_2` 放宽超时，`Rob` 改用 `clang++`；仅 `AXI4RAM` `exit-15`） | `rocket/memsweep_20261211/results.tsv`、`BOOM/memsweep_20261211/results.tsv`、`BOOM/memsweep_20261211_unverified/*.log` |
| 缓存端到端功能测试台（独立手写黄金） | — | **10 / 10 PASS**（`tb_dcache` + `tb_probe`×8 seeds + `tb_icache`） | `tools/cachetb.py`、`BOOM/cachetb_20261211.log` |
| 仓库回归单测（`pytest -q`） | **57 / 57 passed** | **57 / 57 passed** | `tests/` |

> **口径边界**：当前无已知对拍 MISMATCH；但除 BOOM 的 DCache/ICache 有独立端到端测试台外，Rocket 整核及 BOOM 非缓存层次子树（前端、发射、写回、LSU、FPU）尚无独立黄金端到端功能测试；`--vs reg-bank` 证明的是 `pyc.async_mem_nm` 与寄存器组降级彼此一致。

---

## 历史记录：2026-11-11 晚三轮（BOOM trim harness 早期里程碑）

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

### 2026-12-08 复测：TestHarness（FIRRTL 3.3.0，565 模块）；12-11 全量对拍

对拍输入 `/home/zhangzijie/rocket-chip/generated-fir/TestHarness.fir`（FIRRTL 3.3.0，565 模块），产物在 `rocket/`。上面 11-12 的数字来自旧输入（FIRRTL 1.1.0、静默降级时期，含 3 个 stub），不能作为当前依据。

输入的已知情况：12-11 的两轮对拍用的是 `TestHarness.fir`（命令行记录在各 `wd_*/check.log` 首行）。`rocket/soc/` 下 12-10 的整核 emit 产物**没有记录输入文件名**，12-08 文档里提到的是同目录的 `TestHarness.stripped.fir`——两者是否同一输入未核实。

- **整核 emit 干净通过**（默认拒绝降级，未加 `--allow-stubbed-mems`）：
  `rocket/soc/TestHarness.mlir` 362,510 行 / 565 `func.func`，**0 个桩**。
  note：`approx_clock=450`、`approx_reset=48`、`real_mem=1`，与 BOOM 整核
  同类（单时钟聚合器的 `clockish drivers -> pyc_rst` 近似），无新增类别。
- **181/181 叶模块等价对拍 MATCH**（`tools/eqsweep.py`；2026-12-11 在当前
  代码上重跑，cycles=200，seed=7；`rocket/eqsweep_20261211/results.tsv`），
  0 pycc-error、0 timeout。
- **含存储器的叶子模块 107/108 MATCH**（`eqsweep.py --mem`，即
  `check --vs reg-bank`：同一模块全部存储器强制降成寄存器组作参照，
  与 `pyc.async_mem_nm` 路径逐拍对比，cycles=400，seed=7；
  `rocket/memsweep_20261211/results.tsv`）。唯一未验证的是 `AXI4RAM`
  （2 Gbit，寄存器组参照无法在合理时间内编译）。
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

## 通用性审计与性能基线（2026-11-12，2026-12-13 更新）

**通用性**（[docs/generality_audit.md](docs/generality_audit.md)，riscv-mini 第三设计实证）：按模块名的行为特判为 **0**（原有 `TageTable` 等 env 门控调试钩子已于 2026-12-11 全部删除）；第三设计 riscv-mini 零适配 parse/emit/pyc-opt 全过（全顶层 93,596 行）；审计发现的 1 个真实语义 bug（SInt mux 扩宽 zext→sext，riscv-mini ImmGenWire 暴露）已合入 `src/fir2pyc/lower.py`。原先记录的 3 处设计调参默认值中，`byte_mem` 单写口限制与静默 stub 已通过迁移至 `pyc.async_mem_nm` 和默认拒绝降级关闭，剩余 2 处为 `ORPHAN_FB` 无条件开与 `_wire_dep_order` 4000 叶上限。

**性能基线**（历史数据，2026-11-12 空激励周期口径，-O0，[docs/perf_baseline.md](docs/perf_baseline.md)）：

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
export PYCIRCUIT_ROOT=/home/zhangzijie/pyCircuit

# 解析统计
python3 -m src.fir2pyc.cli parse <file.fir>
# 单模块发射 + 工具链验证
python3 -m src.fir2pyc.cli emit <file.fir> --module <Mod> -o out.mlir
"$PYCIRCUIT_ROOT/.pycircuit_out/toolchain/install/bin/pyc-opt" out.mlir -o /dev/null
# 全电路（层级 instance，自底向上推断）
#   默认：任何存储器/模块降级为 stub 即拒绝并 exit 1
#   --allow-stubbed-mems  放行（降级对象读恒 0）
#   --stub-oversized-mems 显式把 >1024 深的存储器整体置 0
python3 -m src.fir2pyc.cli emit <file.fir> --top <Top> [-o top.mlir]

# 单模块等价对拍（普通叶子 vs evalfir；含存储器叶子加 --vs reg-bank）
python3 -m src.fir2pyc.cli check <file.fir> --module <Mod> --cycles 200 --seed 7
FIR2PYC_BUILD_TIMEOUT=3600 python3 -m src.fir2pyc.cli check <file.fir> --module <Mod> --cycles 400 --seed 7 --vs reg-bank

# 批量叶子 / 存储器叶子全量对拍
python3 tools/eqsweep.py <file.fir> --out <outdir> --jobs 12 --cycles 200 --seed 7
python3 tools/eqsweep.py <file.fir> --mem --out <outdir> --jobs 12 --cycles 400 --seed 7

# BOOM DCache / ICache 端到端功能测试台（现场重建模型并跑 10 项测试）
python3 tools/cachetb.py

# 仓库单元测试
pytest -q
```

解释器：本机 `python3` / `python` 解析到 3.11，**没有装 pytest**；12-11 以来的全部对拍与
单测都是在 Python 3.9（`/usr/bin/python3`，pytest 8.4.2）上跑的。上面命令里的
`python3` 请按 `/usr/bin/python3` 执行，否则 `pytest` 报 `No module named pytest`。
不要四条扫描同时跑：大参照模块会因机器负载越过构建时限（见"已知边界"）。

pycc 工具链：`$PYCIRCUIT_ROOT/.pycircuit_out/toolchain/install/bin/{pycc,pyc-opt}`（可用 `$PYCC` 覆盖）。
发射契约：[docs/pyc_emit_contract.md](docs/pyc_emit_contract.md)。

## 架构

- `src/fir2pyc/fir_parser.py` — FIRRTL 3.3.0 / 1.x 文本解析器（行式 + 缩进块）
- `src/fir2pyc/lower.py` — lowering 引擎：
  - 类型拍平（flip XOR）+ 聚合/向量/bundle 展开
  - last-connect-wins 折叠 + 双向聚合 connect（FIRRTL 3 flipped 成员反向）
  - 30 种原语映射（含有符号/无符号选择、动态移位、popc 等）
  - 跨层级裸 UInt 宽度推断（自底向上 + hint 不动点 + 孤儿兜底）
  - 层级 instance（`pyc.instance`）+ 内存寄存器堆 / `pyc.async_mem_nm` 降级
  - v2p 复位 tie-off 约定（`%pyc_rst`/`%pyc_clk` tie-off）
- `src/fir2pyc/evalfir.py` — 周期级参考求值器（普通叶子对拍 golden）
- `src/fir2pyc/eqcheck.py` — 等价对拍驱动（`--vs evalfir` 与 `--vs reg-bank`，含进程组超时回收与 GCC `-fno-ipa-sra` 探测）
- `src/fir2pyc/cli.py` — CLI 入口（`parse` / `emit` / `check`）
- `tools/eqsweep.py` — 批量叶子 / 存储器叶子等价对拍调度器
- `tools/cachetb.py` — BOOM DCache / ICache 端到端测试台重建与执行脚本
- `tools/masstest.py` — 批量 emit + `pyc-opt` 冒烟脚本
- `tests/` — 回归测试套件（`test_async_mem_nm.py`、`test_evalfir_flip_ports.py`、`test_top_level_dyn_lhs.py`）

**文档导航**：[docs/pyc_emit_contract.md](docs/pyc_emit_contract.md)（pyc textual MLIR 发射契约）· [docs/fix_20261207.md](docs/fix_20261207.md)（12-07 起按日累积的修复记录）· [docs/generality_audit.md](docs/generality_audit.md)（通用性审计）· [docs/artifact_provenance.md](docs/artifact_provenance.md)（Rocket/BOOM 产物来源：fir2pyc 直连 vs Verilator）· [docs/eqcheck_*.md](docs/)（11 月叶子对拍 sweep 快照）· [docs/perf_baseline.md](docs/perf_baseline.md)（11-12 性能基线）。

## 已知边界（v1）

- **对拍的两个模型都是 fir2pyc 自己的产物。** `--vs evalfir` 的参照是纯 Python 的 `evalfir.py`，`--vs reg-bank` 的参照是同一模块的另一份 fir2pyc 发射（存储器降成寄存器组）。所以本仓库的对拍证据不依赖 Verilator，也不构成与外部工具链的交叉验证；外部对照只有 `rocket/minimal/ref*/Top.sv` 两个 firtool 最小参考件，以及 [docs/eqcheck_rocket_core.md](docs/eqcheck_rocket_core.md) 的 pycc-Verilog 对 firtool 参考对拍（11-27～11-29，输入为 `Rocket.sa.fir` 核级 + SoC 级锁步）。整核端到端：Rocket 只有 `rocket/soc/L3_TestHarness/soc_run.cpp` 的"构造 + 复位 + 空跑 2000 拍"，没有加载程序；BOOM 只有 DCache / ICache 两个缓存模块有带独立黄金的功能测试台。
- evalfir 等价对拍只覆盖**不含存储器**的叶子模块：含 `Inst` 的模块
  （BOOM 的 `BoomMSHR`、`BoomDuplicatedDataArray`、`L1MetadataArray` 等）
  从未对拍，`check` 报 `golden setup failed`（exit 3），既未通过也未失败。
  见 [docs/fix_20261207.md](docs/fix_20261207.md) §6。
  含存储器但不含 `Inst` 的叶子另有一条验证路径：`check --vs reg-bank` /
  `tools/eqsweep.py --mem`，用「同一模块的寄存器组降级」作参照去对拍
  `pyc.async_mem_nm` 降级（见下）。它验证的是**两种降级彼此一致**，不是
  对 FIRRTL 语义的独立验证。
- evalfir 曾对 flip 端口 bundle 的 bulk connect 不建反向驱动（2026-12-07 修复）：
  TileLink `autoanon`、Arbiter 的 `connect out[0].a, ports_*[0]`、Rocket
  `connect io.mem, io.requestor[0]` 这四种形态下 golden 恒给 0，与 C++ 模型失配
  （firtool 仲裁确认 C++ 侧正确）。修复后 285 叶子全量重跑 **285/285 MATCH**
  （2026-12-11 在当前代码上重跑仍为 285/285，cycles=200，seed=7）；
  批量工具 `tools/eqsweep.py`，回归 `tests/test_evalfir_flip_ports.py`。
  见 [docs/fix_20261207.md](docs/fix_20261207.md) §8–9。
- >1024 深度 SRAM 走 `pyc.async_mem_nm`（每个字段一个 op，N 读口 × M 写口；
  `pyc.byte_mem` 已在上游 4cf5d0f 删除）。2026-12-07 修复了地址未按字节
  缩放、写 strobe 只覆盖低字节两个缺陷；2026-12-10 迁移到新 op 后，原先
  无法映射的两类——**≥2 个写口**（byte_mem 只有一个写口）和**读馈给同一
  存储器的写**（原判为组合读写环）——都能正常映射了。剩余的不可映射情形
  只有读口 >64（op 上限）：`emit` **默认拒绝**（exit 1、不写文件、逐条报
  出），`--allow-stubbed-mems` 才降级为读 0；模块 emit 失败的常量 0 回退
  同样纳入。BOOM 整核在新默认下 emit 成功，零降级。
  见 [docs/fix_20261207.md](docs/fix_20261207.md) §7。
  回归见 `tests/test_async_mem_nm.py`；
  `--stub-oversized-mems` 可整体置 0。
- 跨模块裸 UInt 宽度同步（CSRFile 实例 io.mcontext 在 BoomCore 中 i-1）
  需全局 InferWidths pass
- `cli check` 依赖 `$PYCC` / `$PYCIRCUIT_ROOT` 指定的 pycc 构建；当前合并后的
  `pyCircuit`（`merge/dev-into-fir2pyc`）上 Rocket 与 BOOM 叶子及存储器叶子对拍均正常通过。
- **`--vs reg-bank` 的参照模型是编译出来的：编译器算错，结论就错。**
  2026-12-11 BOOM 存储器对拍里 6 个 `TageTable` 报 MISMATCH（不匹配的
  cycle/端口数 24–133，每模块 400 拍 × 12 输出叶），而两种降级其实都对——是 GCC 11 的 IPA-SRA 在 `-O2` 下把运行时库的
  宽变参 `concat`（`pyc_bits.hpp`）编译错了：512 个 1 位寄存器里有 248 个被
  判为「使用未初始化值」并优化成 0，参照模型读回全 0。同一份源码在 `-O1`、
  `-O0`、关掉 ipa-sra、以及 `clang++ -O2` 下都正确。`eqcheck` 现在先探测
  编译器是否支持，支持才加 `-fno-ipa-sra`（clang 没有这个选项）；两侧模型
  始终用同一组编译选项。回归 `tests/test_async_mem_nm.py::TestRunnerCompiler`。
  `$FIR2PYC_CXX` / `$FIR2PYC_CXXFLAGS` 可换编译器/选项，用来隔离编译器问题。
  **注意**：手工用 GCC 11 `-O2` 编译生成的 C++ 模型时也应加 `-fno-ipa-sra`（或改用 `-O1` / `clang++`）。
- **对拍「未得结论」不等于「不一致」。** `check` 的每个模型编译/运行默认各限
  300 s（可用 `$FIR2PYC_BUILD_TIMEOUT` 调整），超时退出码为 5（`eqsweep` 记为 `inconclusive`），什么都没比较。
  参照寄存器组达到数千个寄存器时（BOOM 的 `Rob`、`BIMBranchPredictorBank`、
  `BranchKillableQueue`/`_2`）在默认 300 s 下会超时；放宽至 `FIR2PYC_BUILD_TIMEOUT=3600`
  后 `BranchKillableQueue` / `BranchKillableQueue_2` / `BIMBranchPredictorBank` 均 **MATCH**，
  `Rob` 换 `FIR2PYC_CXX=clang++` 后亦 **MATCH**（400 拍，256 输出叶，1529 s）。
  `inconclusive` / `timeout` / `pycc-error` / `exit-N` 的模块都是**未验证**，不能计入通过，也不是失败。
  **机器负载会把边缘模块推过线。** `TageTable_3` 的参照编译约需 280 s，贴着 300 s 默认上限：
  2026-12-11 批量扫描 319 s 判 MATCH，2026-12-13 四条扫描并发（约 48 个 `cc1plus`）时被判
  `pycc-error`（`cc1plus` 被 Terminated），空闲机器上单独复跑 280 s **MATCH**。看到这类
  `Terminated` 结尾的 `pycc-error`，先单独复跑或放宽时限，再判断是不是模型问题。
  同一天 `TageTable_2` 在并发下是 `inconclusive`、在 12-11 的批量里是 `pycc-error`，空闲下放宽时限 287 s **MATCH**。
  超时的子进程树现在整组回收（`eqcheck._run_killing_group`）：此前超时只杀
  `c++` 驱动进程，子进程 `cc1plus` 各带着 ~1.6 GB 活到扫描结束之后。
  回归 `tests/test_async_mem_nm.py::TestTimeoutReapsProcessTree` 与 `TestBuildTimeout`。
