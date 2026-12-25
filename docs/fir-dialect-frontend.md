# FIRRTL 方言前端

fir2pyc 的唯一输入路径：firtool 把 FIRRTL 转为 generic FIRRTL 方言 MLIR，
前端读取该 MLIR，重建 `fir2pyc.ast` 定义的模块 AST，再交给 `lower.py` 降级。
`emit` 子命令接收 `.fir` 时先调用 firtool；`emit-mlir` 直接接收已转换的 MLIR。

    .fir --firtool--> generic FIRRTL 方言 MLIR --walk/ir/to_ast--> AST --lower--> pyc MLIR

## 输入版本

- 目标输入为 FIRRTL 3.x，firtool 与 circt Python 绑定版本须一致（1.62.0）。
- FIRRTL 1.x 写法经 `to_ast` 兼容处理，见下节。

## FIRRTL 1.x 兼容

Chisel 3.5 等旧版本生成的 FIRRTL 1.1.0 可由 firtool 1.62 读取，但有两处写法需要特别处理：

- **常量下标的子访问**：1.x 把常量向量下标写成子访问（`v[UInt<1>("h0")]`），
  3.x 写成 `v[0]`。`to_ast._h_subaccess` 把区间内的常量下标折叠为 `subindex`。
  这是因为降级逻辑（`_lhs_leaf_list`）要求动态下标位于访问链中所有静态环节之前；
  未折叠时会报 `bad index`。越界的常量下标保留为子访问。
- **整数字面量**：1.x 头部要求 `UInt<W>("h..")` 形式，firtool 拒绝 `0h..` 基数写法。
  对 `.fir` 文本做字面量改写时须保持原文件的写法。

验证：`tests/test_const_subaccess.py`。

## 解析方式

不手写 MLIR 解析器。使用 circt 绑定解析 generic 形式：

    pip install circt==1.62.0

`circt.ir.Module.parse(text)` 配合 `Context.allow_unregistered_dialects = True`
将 generic 形式解析为真实的 MLIR 对象（操作、区域、块、块参数、属性与类型）。

限制：wheel 中不含 FIRRTL 方言，无法解析 pretty（自定义语法）形式，输入必须是
`--mlir-print-op-generic` 输出。操作为通用 `Operation` 对象（通过 `operation.name`、
`operands`、`results`、`attributes` 访问，没有类型化访问器），类型只能以字符串形式获取。

## generic 形式对照

| | pretty | generic |
| --- | --- | --- |
| 字段 | `%io[q]` | `{fieldIndex = 1 : i32}` |
| 端口 | `@M(in %clock: ..., out %io: ...)` | `^bb0(%arg0: ...)` 加 `portNames` / `portDirections` |
| 多结果 | `%w_data, %w_port = ...` | `%1:2 = ...`，引用为 `%1#0` |
| 名字 | `interesting_name` | `name = "x", nameKind = #firrtl<name_kind interesting_name>` |

`portDirections` 是位掩码：第 i 位为 1 表示端口 i 是输出（时钟/复位/io 为 `-4 : i3`，
五个输入加一个输出为 `-32 : i6`）。字段名通过操作数的 bundle 类型按 `fieldIndex` 还原。

## 模块组成

| 文件 | 职责 |
| --- | --- |
| `src/fir2pyc/firdialect/walk.py` | 通过 circt 绑定遍历 MLIR，得到 `CircuitDecl` |
| `src/fir2pyc/firdialect/ir.py` | 方言层 IR（操作、类型、模块） |
| `src/fir2pyc/firdialect/to_ast.py` | `CircuitDecl` → `ast.Circuit` |
| `src/fir2pyc/fir_to_ast.py` | `.fir` → firtool → `CircuitDecl` → `ast.Circuit` |
| `src/fir2pyc/cli.py` | `emit`（含 firtool）与 `emit-mlir` 子命令 |

## 白名单策略

转换采用白名单。`to_ast.py` 为每个受支持的 `firrtl.*` / `chirrtl.*` 操作提供一个处理函数。
不在白名单中的操作抛出 `UnsupportedOpError`，报告源位置、操作名与原文，不产生任何输出。
每新增一个操作，需同时添加处理函数与对应单元测试。

无硬件语义的操作（`firrtl.assert`、`firrtl.printf`、`firrtl.skip`、`firrtl.attach`）
显式登记为空操作，不使用兜底规则。

## 与文本前端的差异

- `reset => (const 0, self)` 在 firtool 解析阶段已被归一为普通 `firrtl.reg`，
  初始化表达式丢失。两种前端对裸寄存器的处理一致：无条件或读取复位信号的裸寄存器
  跟随 next 且不复位，其他有条件的寄存器保持上电初值 0。
- `firrtl.invalidvalue` 是值而非语句。
- 宽度推断与文本前端相同：裸 `!firrtl.uint` 表示“宽度未知”。
