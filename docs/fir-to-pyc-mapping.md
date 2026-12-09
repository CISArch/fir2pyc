# FIR → pyc 映射

本文记录 FIRRTL 方言（`firtool --parse-only --mlir-print-op-generic` 的输出）
经本前端转换成 pyc MLIR 的对应关系。输入固定为 FIRRTL 3.3.0。

两条前端（`.fir` 文本 / FIR 方言 MLIR）产出的 AST 相同，因此
`src/fir2pyc/lower.py` 一行未改。下文左列是方言 op，中间是 AST 节点，
右列是 lower.py 发射的 pyc op。

## 流水线

    .fir --firtool--> generic.mlir --walk.py--> CircuitDecl --to_ast.py--> AST
         --lower.py--> pyc MLIR

| 阶段 | 文件 | 职责 |
| --- | --- | --- |
| 解析 | firtool | FIRRTL 文本 → FIR 方言，并按通用语法重打印 |
| 结构化 | `walk.py` | circt 绑定遍历 op 树 → `CircuitDecl` |
| 映射 | `to_ast.py` | 白名单 op → `fir_parser` AST |
| 降级 | `lower.py` | AST → pyc MLIR（与文本前端共用） |

## 模块与端口

| 方言 | AST | pyc |
| --- | --- | --- |
| `firrtl.circuit` | `Circuit(name)` | `module attributes {pyc.top = @X, pyc.frontend.contract = "pycircuit"}` |
| `firrtl.module` | `Module(name, ports, body)` | `func.func @X(...)`，函数属性带 `pyc.kind/pyc.base/pyc.params/pyc.struct.*` |
| `firrtl.extmodule` | `Module(ext=True, defname, params)` | `pyc.ext_module @X {arg_names, result_names}` |
| 块参数 + `portNames`/`portDirections` | `Port(direction, name, type)` | 函数参数；方向位 i 置 1 表示第 i 个端口是 output |

端口规则：

- bundle/vector 端口按叶子展开，参数名是 `<端口>.<字段>`（叶子路径用 `.` 连接）。
- 字段的 `flip` 把方向取反：顶层 `out` 且字段 `flip` 的叶子是输入。
- 每个函数额外追加两个参数 `pyc_clk`、`pyc_rst`（`!pyc.clock` / `!pyc.reset`）。

## 类型

| FIR 类型 | 内部表示 | pyc 类型 |
| --- | --- | --- |
| `!firrtl.uint<N>` | `FirType("uint", N)` | `iN` |
| `!firrtl.uint`（裸） | `width = -1`，未知 | 由驱动推断后再定 |
| `!firrtl.sint<N>` | `FirType("sint", N)` | `iN`（位模式相同） |
| `!firrtl.clock` | `clock` | `!pyc.clock` |
| `!firrtl.reset` / `asyncreset` | `reset` / `asyncreset` | `!pyc.reset` |
| `!firrtl.bundle<...>` | `bundle`，字段含 flip | 展开为多个标量 |
| `!firrtl.vector<T, N>` | `vector(elem, N)` | 展开为 N 个标量或按整宽度处理 |
| `!firrtl.const.<T>` | 去掉 `const.` 前缀 | 同 T |
| `!chirrtl.cmemory<T, N>` | `cmemory(elem, N)` | 存储（见下节） |

裸宽度（`!firrtl.uint`）表示“宽度未指定”，与文本前端一致，交给原有的
宽度推断处理；常量总是带显式位宽。

## 表达式

| 方言 op | AST | pyc |
| --- | --- | --- |
| `firrtl.constant` / `firrtl.const` | `Expr(kind="lit", value, width)` | `pyc.constant`（集中在函数开头） |
| `firrtl.constCast` / `resetCast` / `asClock` | 直接绑定操作数 | 无（类型转换不产生 op） |
| `firrtl.subfield` | `Expr("subfield", base, name)`；名字由 `fieldIndex` + 操作数 bundle 类型还原 | 叶子映射到对应参数/线网 |
| `firrtl.subindex` | `Expr("subindex", base, idx)` | 静态下标 |
| `firrtl.subaccess` | `Expr("subaccess", base, index)` | 动态下标展开为 `pyc.mux` 链 |
| `firrtl.invalidvalue` | `Expr(lit 0)`（未驱动，按 0 处理） | `pyc.constant 0` |

原语（`Expr("prim", op, args, consts)`）到 pyc 的对应：

| FIRRTL | pyc | 说明 |
| --- | --- | --- |
| `add` `sub` `and` `or` `xor` | `pyc.add` 等 | 宽 `max(wa,wb)`，add/sub 多一位 |
| `mul` | `pyc.mul` 等价 | 宽 `wa+wb` |
| `div` `rem` | 对应除法/取余 | 3.3.0 新增 `firrtl.div` 也在白名单 |
| `eq` `neq` `lt` `leq` `gt` `geq` | `pyc.eq` 等比较 | 结果 `i1` |
| `not` `neg` | `pyc.not` / 取负 | neg 多一位 |
| `bits(a, hi, lo)` | `pyc.extract` | 宽 `hi-lo+1`；常量下标来自 `consts` |
| `cat` | `pyc.concat` | A 为高位 |
| `pad` | `pyc.zext` | 目标宽度来自 `consts` |
| `head` `tail` | `pyc.extract` 变体 | 宽 `n` / `w-n` |
| `shl` `shr` `dshl` `dshr` | `pyc.shl` `pyc.shli` 等 | 动态位移 |
| `mux` | `pyc.mux` | 见下节 when |
| `andr` `orr` `xorr` | 归约 | 结果 `i1` |
| `asUInt` `asSInt` | 位模式重解释 | 不产生 op |
| `cvt` | 符号扩展 | 宽 `w+1` |
| `validif` | 取第二个操作数 | 有效性提示，无硬件 |

## 语句

| 方言 op | AST | pyc |
| --- | --- | --- |
| `firrtl.wire` | `Wire(name, type)` | `pyc.wire : iN` |
| `firrtl.reg` | `Reg(name, type, clock)` | `pyc.reg clk, rst, en, d, init` |
| `firrtl.regreset` | `Reg(..., reset, init)` | 同上，rst 用真实复位信号 |
| `firrtl.node` | `Node(name, expr)` | 内联到使用者，或 `pyc.wire` |
| `firrtl.strictconnect` `firrtl.connect` | `Connect(lhs, rhs)` | `pyc.assign` |
| `firrtl.when` | `When(cond, then, els)` | 展平为 `pyc.mux` 链（无 region） |
| `firrtl.skip` | `Skip` | 无 |
| `firrtl.printf` `firrtl.assert` | 丢弃（无硬件语义） | 无 |
| `firrtl.instance` | `Inst(name, module)` | `pyc.instance @Callee(...)` |

顺序与 SSA：

- 函数内先出常量，再出 `pyc.wire` 声明，随后是存储/寄存器/实例与它们需要的组合 op，最后集中 `pyc.assign`，以 `return` 结束。
- `pyc.wire` 是定义、`pyc.assign` 是写，因此 assign 可以晚于使用——这正是 `when` 与实例反馈需要的前向引用机制。
- 唯一硬约束是 SSA 支配：每个操作数必须在使用前定义。

`when` 的展开：条件成为 `pyc.mux` 的选择端，分支内每个被写目标各自累成一条
mux 链（后写覆盖先写），因此没有 block/region，产物是单一线性函数体。
寄存器在无 `reset` 时按“永不复位”处理：`en` 取常量 1，`init` 用一条
额外 mux 链表达（`unreset_reg` 近似）。

## 存储

| 方言 | AST | pyc |
| --- | --- | --- |
| `chirrtl.combmem` | `MemDecl(kind="cmem", type, depth)` | 见下 |
| `chirrtl.seqmem` | `MemDecl(kind="smem", ...)` | 见下 |
| `chirrtl.memoryport` | 记录端口名与方向（`direction` 0=infer 1=read 2=write 3=readwrite） | — |
| `chirrtl.memoryport.access` | `MemPort(portkind, name, mem, index, clock)` | 读/写端口 |

深度选择（`lower.py` 的既有策略，未改）：

- 深度不超过 `--mem-reg-bank-cap`（默认 64）→ 寄存器堆实现。
- 更深 → 真实存储，实际发射的是 `"pyc.async_mem_nm"`（异步读、同步写）：
  `DEPTH` 以**字节**计，地址需左移 `log2(每项字节数)`，写掩码宽度
  `ceil(dataW/8)`，操作数依次为 `ren, raddr, wv, waddr, wdata, wstrb, clock`。
- `pyc.sync_mem` **不使用**：它是“注册旧数据读”且只支持单读口，与寄存器堆
  返回新数据的语义不一致。
- 代码注释与报错文案里仍写着历史名 `pyc.byte_mem`，但没有任何实际发射
  （`grep '= "pyc.byte_mem"' lower.py` 为空），属于待清理的注释。
- 该存储只支持 1 读 1 写；多端口深存储退回寄存器堆或报错。

存储按**字段**展开：每个 bundle 叶子路径一条独立存储，读端口复用同一组写数据。

## 实例与黑盒

- `firrtl.instance` 的模块名来自 `moduleName = @X`；结果按被引用模块的端口顺序对应。
- 被引用模块若在输入里缺失，映射阶段直接报错（不猜测端口）。
- `firrtl.extmodule` 的端口来自 `portNames`/`portTypes`/`portDirections` 属性，
  没有块参数；`defname` 与 `parameters` 原样带到 AST。

## 白名单政策

`to_ast.py` 用一张表登记支持的 op，一项一个函数。表外的 op 抛
`UnsupportedOpError`，消息含 `文件:行`、op 名与原文，**不产生任何输出**：

    error: tests/fixtures/firdialect/3.3.0/X.mlir:122: unsupported op 'firrtl.resetCast': ...

扩展流程：报错 → 加一个 handler + 一个单测 → 重跑夹具。禁止 catch-all
静默跳过；`printf`/`assert`/`skip` 这类无硬件语义的 op 也是显式登记后丢弃。

## 验证

    # 生成通用语法
    firtool --parse-only --mlir-print-op-generic in.fir -o generic.mlir

    # 新前端
    PYTHONPATH=src python3 -m fir2pyc.cli emit-mlir generic.mlir --module M -o new.mlir

    # 与文本前端逐字节比对
    PYTHONPATH=src python3 -m fir2pyc.cli emit in.fir --module M -o ref.mlir
    tools/compare_cpp.sh ref.mlir new.mlir

判据：`IDENTICAL`。M0 用 `ClockCrossingReg_w43` 已达成（6033 字节）。

## 已知差异与限制

- `reset => (const 0, self)` 这种“永不复位”写法在 firtool 解析阶段已被归一成
  普通 `firrtl.reg`，前端拿不到原写法；语义等价，但日志统计口径会变。
- `firrtl.invalidvalue` 是值而非语句，这里按 0 处理。
- `firrtl.attach` 目前不在白名单。
- 名字靠 `name` 属性；没有 `name` 的临时值用 SSA 号命名（如 `3`）。
- 类型只能从打印字符串重建，未注册方言的类型不保证有强类型访问器。
- 依赖 `circt==1.62.0`，必须与 firtool 版本配对。