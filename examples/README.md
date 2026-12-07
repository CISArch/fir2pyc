# fir2pyc 输入样例

三个 `.fir` 文件，从"最小可读"到"真实整芯片"，用来看输入长什么样、以及 fir2pyc 把它变成什么。

| 文件 | 规模 | 用途 |
|------|------|------|
| `demo.fir` | 46 行 / 2 模块 | 手写注释版，覆盖 reg/when/bits/cat/mux/inst 等核心语法，最适合入门阅读 |
| `rocket_intxbar.fir` | 19 行 / 1 模块 | 从真实 Rocket FIRRTL 里抽出的最小模块（`IntXbar`），可看到 Chisel 生成的原始形态（`is invalid`、`@[...]` 源码位置、bundle 端口） |
| `~/temp/fir/rocket_TestHarness_DefaultConfig.fir` | **275,367 行 / 22 MB / 553 模块** | 真实 `freechips.rocketchip.system.DefaultConfig` 全芯片（含 Rocket 核 + L1/L2 + TileLink 互连 + Debug Module + BootROM）。gz 压缩后 2.2 MB |

## 快速查看

```bash
cd ~/pycircuit-workspace/fir2pyc

# 1) 只做语法解析，看统计
PYTHONPATH=src python3 -m fir2pyc.cli parse examples/demo.fir

# 2) 转成 pyc textual MLIR
PYTHONPATH=src python3 -m fir2pyc.cli emit examples/demo.fir --top Top -o /tmp/demo.mlir
cat /tmp/demo.mlir

# 3) 真实模块
PYTHONPATH=src python3 -m fir2pyc.cli emit examples/rocket_intxbar.fir --top IntXbar -o /tmp/ix.mlir
cat /tmp/ix.mlir

# 4) 全芯片（emit 约 5 分钟，产出 ~1.3M 行 MLIR）
PYTHONPATH=src python3 -m fir2pyc.cli emit \
  ~/temp/fir/rocket_TestHarness_DefaultConfig.fir \
  --top TestHarness -o /tmp/rk.mlir
```

## 这些 .fir 是怎么来的

FIRRTL 是 Chisel 的编译中间表示，由 Chisel 的 `firtool`（或老版 `firrtl` jar）从 Scala 设计导出：

```bash
# rocket-chip 侧（sbt）
cd rocket-chip
sbt "runMain freechips.rocketchip.system.Generator \
     --dir generated-src --name freechips.rocketchip.system.DefaultConfig \
     --infer-rw --repl-seq-mem"

# 产物即 generated-src/freechips.rocketchip.system.DefaultConfig.fir
# 注意：这是 CHIRRTL 形态（含 mem/mport），fir2pyc 直接吃这个，不需要先跑 firtool
```

老版流程里 `firtool` 会把 `.fir` 变成 Verilog，再交给 Yosys —— **fir2pyc 的价值就是跳过这两步**。

## 阅读要点

1. **`module` = MLIR 的 `func.func`**，端口进参数、输出进返回值；`pyc_clk`/`pyc_rst` 是 fir2pyc 追加的两个参数。
2. **bundle/vector 会被拍平**：`auto: {int_in: UInt<1>[2], int_out: UInt<1>[2]}` → 4 个独立 `i1` 参数（见 `rocket_intxbar.fir` 的 MLIR 输出）。
3. **`is invalid`** 是 Chisel 的"初始化占位"，表示该 leaf 无驱动 —— fir2pyc 会把无驱动 leaf 落到常量 0。
4. **`<-` 与 `<=`**：`<-` 是 bulk connect（可能翻转/flip），`<=` 是逐叶 connect；同一目标多次 connect 时**最后一行生效**（last-connect-wins）。
5. **`@[File.scala 行:列]`** 是 Chisel 埋的源码位置注释，fir2pyc 解析后丢弃。
6. **`when/else`** 不是控制流，是优先级 mux 链；`reg` 的更新语义靠 connect 与条件叠加推导出来。
