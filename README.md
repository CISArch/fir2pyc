# fir2pyc

fir2pyc 把 FIRRTL（`.fir`，FIRRTL 3.x）转换为 pyCircuit 的 textual MLIR，
供 `pycc` 继续编译为 Verilog 或 C++ 模型。

输入由 CIRCT 的 `firtool` 解析为 generic FIRRTL 方言 MLIR，fir2pyc 再把它
降低为 pyc 方言。转换过程不经过 Verilog 与 Yosys。

## 环境

- Python 3.11+
- CIRCT Python 绑定，与 firtool 版本一致，固定为 **1.62.0**：

  ```bash
  pip install -r requirements.txt   # circt==1.62.0, pytest
  ```

- firtool 1.62.0。通过 `FIRTOOL` 环境变量指定路径，未设置时在 `PATH` 中查找：

  ```bash
  export FIRTOOL=/path/to/firtool-1.62.0/bin/firtool
  ```

## 使用

运行前设置 `PYTHONPATH=src`（包位于 `src/fir2pyc`）。

```bash
# 解析并输出模块统计
PYTHONPATH=src python3 -m fir2pyc.cli parse design.fir

# .fir -> pyc textual MLIR
PYTHONPATH=src python3 -m fir2pyc.cli emit design.fir --top Top -o out.mlir

# 已经由 firtool 转好的 FIRRTL 方言 MLIR
PYTHONPATH=src python3 -m fir2pyc.cli emit-mlir design.mlir --top Top -o out.mlir

# 周期级等价检查：evalfir 参考模型 vs pycc 生成的 C++ 模型
PYTHONPATH=src python3 -m fir2pyc.cli check design.fir --module Leaf --cycles 100
```

`python3 -m fir2pyc.cli <子命令> --help` 查看完整参数。

### 常用选项（`emit` / `emit-mlir`）

| 选项 | 作用 |
|---|---|
| `--top NAME` | 顶层模块名，缺省为 circuit 名 |
| `--module NAME` | 只降低单个模块 |
| `--stub-extmodules` | 将外部模块替换为常量桩 |
| `--keep-extmodules A,B` | 保留指定外部模块为 `pyc.ext_module` |
| `--ext-registered A,B` | 标记保留的外部模块为已注册（输出注册化） |
| `--stub-oversized-mems` | 超大存储器替换为桩（会导致读出 0，慎用） |
| `--mem-reg-bank-cap N` | 存储器寄存器分组上限，默认 64 |
| `--rewrite-literal OLD=NEW` | 改写源文本中的字面量 |
| `--strict-widths` | 宽度不匹配时报错而非告警 |

`check` 的主要选项：`--cycles`、`--seed`、`--logic-depth`、`--vs {evalfir,reg-bank}`、
`--golden-only`、`--workdir`。

## 目录结构

```
fir2pyc/
├── src/fir2pyc/
│   ├── cli.py           命令行入口（parse / emit / emit-mlir / check）
│   ├── fir_to_ast.py    .fir → firtool → AST 的入口
│   ├── firdialect/      读取 firtool 输出的 generic MLIR（walk / ir / to_ast）
│   ├── ast.py           前端与降低共享的模块 AST
│   ├── lower.py         AST → pyc textual MLIR
│   ├── literal_rewrite.py  FIRRTL 字面量的词法级改写
│   ├── evalfir.py       周期级 FIRRTL 参考求值器
│   └── eqcheck.py       evalfir 与 pycc C++ 模型的等价检查
├── tests/               pytest 用例与 firdialect 夹具
├── tools/               批量测试与对拍脚本
├── examples/            示例 .fir 与外部模块桩（rocket-ext）
├── docs/                设计与映射规范
└── requirements.txt
```

数据流：`.fir` →（firtool）→ generic MLIR →（`firdialect`）→ `ast` →（`lower`）→ pyc MLIR。
`evalfir` 与 `eqcheck` 是独立的检查路径，不参与转换。

## 示例

`examples/` 中有两个可直接运行的输入：

```bash
PYTHONPATH=src python3 -m fir2pyc.cli emit examples/demo.fir --top Top -o <输出目录>/demo.mlir
PYTHONPATH=src python3 -m fir2pyc.cli emit examples/rocket_intxbar.fir --top IntXbar -o <输出目录>/ix.mlir
```

## 测试

```bash
pytest tests/
```

测试依赖 firtool。未设置 `FIRTOOL` 时相关用例会失败。

## 文档

- `docs/fir-dialect-frontend.md`：FIRRTL 方言前端的结构、解析方式与 FIRRTL 1.x 兼容。
- `docs/fir-to-pyc-mapping.md`：FIRRTL 方言 op 到 pyc op 的映射表与白名单策略。
- `docs/pyc_emit_contract.md`：pyc textual MLIR 的发射契约（类型、属性、op 语法与约束）。
