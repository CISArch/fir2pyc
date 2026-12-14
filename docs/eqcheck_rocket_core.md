# fir2pyc 等价对拍：Rocket 核整核（pyc MLIR → pycc Verilog 对 firtool 参考）

> **2026-12-14 归档审校与更新**：
> - 原 `/tmp/rk_verify/archive/pycc_rocket_20261127`（及 `20261201`）中的历史生成物（旧版 `Rocket_cur.{mlir,v}`、旧 `byte_mem` 时代 `ICache_cur.mlir`、残缺的 `reference/` 与 `runtime/`）以及 `/tmp/rk_verify/` 下 ~15 GB 临时构建目录**已失效并清理**。
> - 经当前 `fir2pyc` + `pycc`（`411051f`，`regs=294 / 4764 bits`，已消除 11 月文档 1.6 节提到的常数/死寄存器差异）重新生成 DUT 并完整复验后，**有效的 SoC 级锁步验证基础设施已自包含归档至 `rocket/soc_lockstep/`**（一键复现：`bash rocket/soc_lockstep/verify_all.sh`，从 `TestHarness.stripped.fir` 现场生成 `firtool -O=debug` golden 与当前 `fir2pyc + pycc` DUT，零历史产物依赖）。
> - 当前重验结果（2026-12-14）：原始 5 个裸机用例（6,001,427 拍）+ 2 个故障注入对照组全部通过；同时接入了 5 个官方公开 `riscv-software-src/riscv-tests`（commit `61d7d48`）小基准（`towers`、`multiply`、`median`、`vvadd`、`qsort`），全部自检 `tohost=1` 且与 `firtool` golden 逐拍 1100 字节抽头零差异 + 1 MB 主存逐字一致。

---

以下为 2026-11-27 ～ 2026-11-29 历史记录（原路径 `/tmp/rk_verify/archive/pycc_rocket_20261127` 已归档/清理）：

- FIRRTL 源：`input/Rocket.sa.fir`（Rocket 核，RV64IMAC，无 FPU / RoCC）。SoC 级另用 `input/TestHarness.stripped.fir`。
- DUT：fir2pyc 发射的 pyc MLIR `pycc_out/Rocket_cur.mlir`（`pyc.top = @Rocket`）→ pycc `--emit=verilog` → `pycc_out/Rocket_cur.v` ＋ `runtime/pyc_*.v`。pycc 选项见 `pycc_out/Rocket_cur.v.stats.json`：`state_opt_policy = off`，`logic_depth_limit = 1024`（实际最大 264）。寄存器 369 个 / 5414 位。发射和 pycc 的命令行没有留在归档里；发射对应 README“用法”里的 `emit <file.fir> --top Rocket`。
- 参考：firtool 对同一份 FIRRTL 的原样输出 `reference/*.sv`（4420 位寄存器）。
- 工具：Verilator 5.050，核级和 SoC 级都是 Verilator 模型。

README“状态”一节的对拍是叶子模块级的 `cli check`（evalfir golden 对 pycc C++ model）。本文是整核：被测是 pycc 发射的 Verilog，参考是 firtool 输出，并且比到了内部寄存器和 SoC 级锁步。

---

## TL;DR

- **整核没有发现功能差异。** 前提是没有初值的寄存器上电为 0（Verilator 缺省）。这个前提下，开环随机激励逐拍比全部输出 34,599,468 拍，内部寄存器逐位比对 16 轮 × 20000 拍，SoC 级锁步 5 个用例 6,006,427 拍，DUT 与 firtool 参考全部一致。两个对照组（旧的 `pyc_rst` 接法、人为翻转 golden 的一个字节）都能报出差异。
- **`pyc_rst` 必须接常数 0**（发射契约的 tie-off 端口），设计复位走 `reset`。把 `pyc_rst` 改接 `reset` 的对照组里，无中途复位每轮只有 0/3 或 1/3 通过，有中途复位全部 0/3。
- **与 firtool 输出的唯一实质区别是上电初值。** 发射出的 MLIR 里有 67 个 `pyc.reg`（782 位：CSRFile 66 个，Rocket 1 个）复位接 `pyc_rst`、使能是字面常量 0，永远不复位也永不装载。firtool 把它们折成常数 0，当前链路留成了触发器。上电全 1 时 `io_ptw_gstatus_*`（34 位）和 `io_fpu_fcsr_rm` 每拍都和参考不同；CSR 扫描激励读 `tdata3`（0x7A3）拿到垃圾值，写进 x6 后功能发散。把网表里剩下的 20 个（169 位）连同 pycc 常数传播后 d 恒为常数的 44 个换成常数的变体，上电全 1 的 16 轮全部一致。
- **建议**：发射时使能是字面常量 0、没有复位的寄存器直接折成常数，与 firtool 一致，这在 fir2pyc 的发射阶段（`lower.py`）就能做；d 恒为常数的那一类要常数传播之后才可见，更适合放在 pycc。
- **规模差**：DUT 比参考多 994 位寄存器，逐位核对过都是冗余位（恒定，或与某个参考位波形相同）；另有 37 位结构上到不了任何输出。
- **边界**：有界拍数的随机 / 定向验证，不是形式证明。RAS、sfence、RoCC、FPU、`cease` 的输出从未有效；SoC 级没有覆盖中断、特权级切换、页表；上电值随机时两侧各随机各的，没法直接对拍，没有做。

---

以下正文与归档目录里的 `results/summary.md` 相同。

## 结论

| 层次 | 做法 | 规模 | 结果 |
|---|---|---|---|
| 核级·端口级 | 开环随机激励同时驱动两侧 Rocket，每个下降沿比全部公共输出（含复位拍） | 28 轮，共 34,599,468 拍 | 全部一致 |
| 核级·内部状态 | 每拍比参考模型的全部 4420 位寄存器 | 16 轮 × 20000 拍 | 全程逐位一致 |
| 核级·对照组 | 同一 DUT、同一激励，只把 `pyc_rst` 改接 `reset`（旧接法） | 8 轮 × 3 种子 | 报出差异（有效数据不一致每轮 23~636 处） |
| 核级·上电全 1 | 没有初值的寄存器上电为全 1（其余同 1.1 / 1.2） | 端口 10 轮 ＋ 状态 6 轮 | 报出差异，全部归因到 pycc 留成寄存器、firtool 折成常数的 24 个寄存器（1.6） |
| 核级·上电全 1·归因 | 同上，DUT 换成把这 24 个寄存器（连同 40 个上电后第一拍就被装载的）换成常数的变体 a1 | 同上 | 全部一致 |
| SoC 级·锁步 | 同一时钟 / 复位 / DMI 驱动两个 SoC，每拍比 1101 个抽头与 DMI 应答，程序结束后再比 1 MB 主存 | 5 个用例，共 6,006,427 拍 | 全部一致 |
| SoC 级·对照组 | 在指定拍人为翻转 golden 快照的 1 个字节 | 2 次 | 都在同一拍报出并点名抽头 |

没有初值的寄存器上电为 0 时，没有发现 DUT 与参考模型的功能差异。上电为全 1 时出现的差异全部来自 pycc 留成寄存器、而 firtool 折成常数的 24 个寄存器（1.6）：这是 pycc 输出与参考实现的一处真实区别，建议 fir2pyc 对这类寄存器做常数折叠。以上都是有界时间内的随机 / 定向验证，不是形式证明；覆盖范围的边界见“已知限制”。

## 1. 核级对拍

测试台由 `verify/gen_tb.py` 生成（`tb/tb_eq3_gold.v`、`tb/tb_eq3_dut.v`）。激励只取决于（端口在 FIRRTL 里的名字，种子），两边逐拍完全相同。
复位：前 3 拍；`midreset=1` 时在 1/3、2/3 处再各复位 3 拍。
`pyc_rst` 按发射契约接常数 `1'b0`（设计复位走 `reset` 端口）。

激励类（`stim_prog.py`、`stim_rules.py`）：0 纯随机；1 核活动画像（按规则约束各端口取值 + 定向随机指令）；2 CSR 扫描；3 DIV 数据流；5 = 2 与 3 交替。

### 1.1 端口级逐拍比对（`results/cmp_*.txt`、`new_cmp_*.txt`）

| 文件组 | 激励类 | midreset | 种子 | 每种子拍数 | 轮数 | 每轮比对拍数 | 结果 |
|---|---|---|---|---|---|---|---|
| `cmp_out_st{0,1,2,3,5}_m{0,1}` | 0/1/2/3/5 | 0/1 | 1–20 | 50000 | 10 | 999,980 | 通过 |
| `cmp_long_st{1,2}_m{0,1}` | 1/2 | 0/1 | 101–104 | 300000 | 4 | 1,199,996 | 通过 |
| `new_cmp_out_st{0,1,2,3,5}_m{0,1}` | 0/1/2/3/5 | 0/1 | 21–50 | 50000 | 10 | 1,499,970 | 通过 |
| `new_cmp_long_st{1,2}_m{0,1}` | 1/2 | 0/1 | 201–204 | 300000 | 4 | 1,199,996 | 通过 |

每轮日志的第二行形如 `stim=1 cycles=300000 midreset=1 种子 101-104: 通过 4 / 4, 对比总拍数 1199996, 异常退出 0`。

### 1.2 内部寄存器逐位比对（`results/state_*.txt`、`new_state_*.txt`，`verify/state_cmp.py`）

种子 1 与 4（新）× 激励类 1/2/3 × midreset 0/1 = 16 轮，每轮 20000 拍，全程比对（含复位拍，不做屏蔽）。

- 参考模型寄存器 4420 位，DUT 寄存器 5414 位。
- **4420 位全程波形相同**（各类激励下其中 1062~2480 位发生过翻转），复位窗口外不匹配 0 位。
- DUT 多出的 994 位：恒 0 的 952~961 位、恒 1 的 16 位、会变化的 17~26 位。会变化的那些逐组核对过（`state_extra_groups.txt`、`coi.txt`）：每组都与某个 golden 位波形相同，是冗余寄存器，不是新的状态。

### 1.3 死状态（`verify/coi.py`，输出 `results/coi.txt`）

| 模块 | 寄存器 | 能到输出的位 | 结构上到不了任何输出的位 |
|---|---|---|---|
| Rocket | 171 | 3098 | 32 |
| CSRFile | 174 | 1945 | 5 |
| IBuf | 15 | 120 | 0 |
| MulDiv | 9 | 214 | 0 |
| 合计 | | 5377 | 37 |

另有 661 位（68 个寄存器）的次态恒等于初值，装进去的永远是复位值；这些位与 golden 一致已由 1.2 的全程比对覆盖。

### 1.4 对照组（`results/oldtie_*.txt`、`oldtie_classify.txt`）

同一 DUT、同一激励，只把 `pyc_rst` 改接 `reset`（旧接法），8 轮 × 3 种子：无中途复位时每轮 1/3 通过或 0/3 通过，有中途复位时全部 0/3。
差异归类（`cmp_classify.py`）：B 无效载荷（valid 未置位的 payload）、C **有效数据不一致**（23~636 处，涉及 `dmem_req_bits_addr`、`imem_btb_update_bits_target`、`trace_insns_0_iaddr` 等）、D 无 valid 限定。
说明比对器能报出真实差异，同时说明 `pyc_rst` 必须接 `1'b0`。

### 1.5 激励活动统计（`results/activity.txt`）

各类激励每类 200000 拍的退休指令、取指请求、load/store、BTB/BHT 更新、sfence、异常、中断、wfi 计数。六类合计退休指令的 opcode 分布以 OP-IMM、SYSTEM、LOAD、LUI、OP 为主。
**六类激励下从未有效的输出（21 个）**：`io_cease`、`io_dmem_req_bits_no_xcpt`、`io_fpu_valid`、`io_imem_ras_update_valid`、`io_imem_sfence_valid`、`io_ptw_sfence_valid`、`io_rocc_cmd_valid`、`io_rocc_mem_replay_next`、`io_rocc_mem_res*` 等。这些路径的等价性没有被随机激励触达。

### 1.6 上电初值（`run_init.sh`、`run_init_a0.sh`、`gen_a0.py`、`mlir_deadregs.py`；`results/init_rr1_*.txt`、`mlir_deadregs.txt`）

前面各节的仿真里，没有初值的寄存器上电都是 0。设计里有一批寄存器不带复位（`rst=pyc_rst`，按契约接 0），在第一次被装载之前它们的值就是上电值。firtool 把其中一批直接折成了常数，pycc 则原样留成 `pyc_reg`。这一节回答：上电值不是 0 时两侧会不会不一样，差别从哪里来。

做法：Verilator `--x-initial unique`，运行时 `+verilator+rand+reset+1`（没有初值的寄存器全部上电为 1）。激励与比对方法同 1.1 / 1.2：端口级 10 轮（激励 0/1/2/3/5 × midreset 0/1，种子 1–5，每种子 50000 拍），内部状态 6 轮（激励 1/2/3 × midreset 0/1，种子 1、4，每种子 20000 拍）。

原始 DUT（`init_rr1_cmp_*.txt`、`init_rr1_state_*.txt`）：端口级 10 轮全部 0 / 5，差异分三种：

| 现象 | 来源 | 性质 |
|---|---|---|
| 35 个输出每拍都不同：`io_ptw_gstatus_*` 34 位（DUT 全 1，golden 全 0）、`io_fpu_fcsr_rm`（7 对 0） | A 类寄存器直接接到输出端口 | 上电后一直存在 |
| 激励 2（CSR 扫描）从第 2080 拍前后起功能发散：4420 位里 354 位波形对不上，`dmem` 地址 / 数据、FPU、RoCC 的操作数随之不同 | 扫描程序读触发器寄存器 `tdata3`（0x7A3）：DUT 读出 `0x0017fffffffffffe`（就是 A 类寄存器的内容），golden 读出 0；写进 x6 后污染操作数 | 真实的功能分歧 |
| `io_dmem_req_bits_dprv`（0 对 3）、`dv`（1 对 0）在头 5 拍不同 | Rocket 里 4 个 1 位寄存器（`pyc_reg_425/479/483/501`）：无复位、d 恒 0 | 只在复位期间和复位释放后 2 拍内，此时 `req_valid` 为 0 |

`tdata3` 这一条是单独确认的（`results/init_rr1_tdata3.txt`）：把 CSRFile 单独例化、扫全部 4096 个 CSR 地址，原始 DUT 与“把 A 类换成常数”的变体只有 0x7A3 一个地址读值不同；在原始 DUT 上探 CSR 端口，第 2079 拍是 `addr=7a3 cmd=1 rdata=0017fffffffffffe`（`read_illegal=0`），同一拍 x6 被写成这个值。

归因（`run_init_a0.sh`）：用 `gen_a0.py` 生成两个只改寄存器例化的 DUT 变体，参考模型不变，重跑上面 16 轮（`init_rr1_a0_*.txt`、`init_rr1_a1_*.txt`）：

| 变体 | 改动 | 端口级（10 轮） | 内部状态（6 轮） |
|---|---|---|---|
| a0 | A 类 20 个寄存器（169 位：`rst=pyc_rst` 且 `en` 恒 0，永不复位也永不加载，全在 CSRFile）换成常数 0 | 每轮 0 / 5，但只剩 `dprv` / `dv`（激励 0 多一个 `signed`），每种子 5~27 拍 | golden 4420 位全部对上；激励 2 的发散消失 |
| a1 | 再把 d 恒为常数的 44 个寄存器（448 位：上面 4 个，加 CSRFile 里 40 个 `en` 恒 1、上电后第一个时钟沿就被装载的）换成常数 | 10 轮全部 5 / 5，含复位拍 | 6 轮全部对上 |

这些寄存器在发射出的 MLIR 里就能看出来（`verify/mlir_deadregs.py`，输出 `results/mlir_deadregs.txt`）：`pyc.reg` 的复位操作数接 `pyc_rst`（契约里的 tie-off 端口），使能操作数是字面常量 `pyc.constant 0 : i1`。这样的寄存器 CSRFile 里有 66 个 / 781 位，Rocket 里 1 个 / 1 位；经过 pycc 之后网表里剩下 A 类 20 个 / 169 位。另有 76 个 / 378 位是复位接设计复位、使能恒 0 的（网表里剩 B 类 24 个 / 141 位）：设计复位之后恒为复位值，a1 变体没有动它们，含复位拍的比对也全部一致。

结论：上电全 1 时的全部差异都来自“firtool 折成常数、pycc 留成寄存器”的 64 个 `pyc_reg`（617 位），其中会影响输出的是 A 类 20 个和 Rocket 的 4 个。按 FIRRTL 语义，不带复位的 `Reg` 初值无定义，pycc 的输出并不违规；但它与参考实现不是逐位等价的，前面的“全部一致”以“这些寄存器上电为 0”为前提（FPGA 上成立）。在 ASIC 上如果这些触发器上电为 1 或不定值，`io_ptw_gstatus_*` 会一直是错的，读 `tdata3` 会得到垃圾值。建议把这类寄存器折成常数，与 firtool 一致：A 类在发射出的 MLIR 里使能就是字面常量 0，fir2pyc 发射时可以直接折掉；d 恒为常数的 Dc 类要经过常数传播才看得出来，更适合在 pycc 的状态优化里处理。a1 变体就是这样做的，仿真全部通过。

## 2. SoC 级锁步

### 2.1 平台（`verify/gen_soc_tb.py`、`verify/build_soc.sh`、`verify/soc_eq.cpp`）

- golden SoC：firtool 原样输出。DUT SoC：片内 Rocket 换成 `pycc_out/Rocket_cur.v`，其余（TileLink 总线、L2 / 系统总线、Boot ROM、调试模块、CLINT 等）两侧相同。
- 同一份时钟 / 复位 / DMI 激励驱动两侧，每个上升沿后比对 1101 个抽头（`core.*` 463 个，其余是 `mem` / `mmio` 等片上互连与 `tohost`）和 DMI 应答。
- 启动：Boot ROM（复位向量 0x10040）只设 a0 / a1 然后 `wfi`；`soc_eq` 通过 DMI 挂起 hart → 程序缓冲写 dpc → 恢复运行，第 742 拍走完（复位释放后第 642 拍），入口 0x80000000。这段 DMI 操作在两侧同步进行，是真实 SoC 启动程序的必经之路。
- 程序结束时 `tohost`（0x80010000）写非零值：`1` 为通过，`(code << 1) | 1` 为失败码。L1D 是写回式的，crt0 退出时扫 64 KB 把脏行挤回主存；`tohost` 出现后再比 50000 拍（`TAIL`），然后比对主存前 1 MB（131072 个字）。

### 2.2 程序（`verify/sw/`）

裸机 C / 汇编，clang `-march=rv64imac -mabi=lp64 -mcmodel=medany -O2 -g`，`link.ld`，`build_sw.sh` 产出 `.hex`。参考实现尽量不依赖与被测指令相同的硬件路径（乘法用半字节表加法、半字部分积；除法用恒等式 `q·b + r == a && r < b`，除零与溢出按规范单列）。

| 程序 | 内容 | golden 单侧 | 锁步拍数 | 主存非零字 | 锁步结果 |
|---|---|---|---|---|---|
| `t_smoke` | 汇编冒烟：启动、tohost | 通过 | 50,902 | 33 | 一致 |
| `t_alu` | ALU 运算、移位、比较、`auipc`、M 扩展全部 8 条指令（含 W 类、除零、溢出、规范表 + 随机对） | 通过 | 2,768,848 | 347 | 一致 |
| `t_mem` | 字节 / 半字 / 字 / 双字读写与符号扩展、写后读前递、错开窗口读、cache 挤出与脏行回写、热点、`fence.i`、`memmove` | 通过 | 2,880,652 | 5274 | 一致 |
| `t_dbg`（`+dbg=50000`） | 调试器插曲：haltreq 挂起 → 抽象命令 64 位读 a0 / a1 → 写 a1 → resumereq → dret 回到被打断的指令 | 通过 | 150,504 | 126 | 一致 |
| `t_dbg`（`+dbg=50017`） | 同上，另一个打断点 | 通过 | 150,521 | 126 | 一致 |

`t_dbg` 的等待循环里带 `mul`（这个核上 66 拍）和 load，让 haltreq 落在乘除单元忙 / 访存进行中的机会更大。恢复后核对 a1 等于写入值、a0 / s0 / s1 等于特征值、累乘值与按实际循环次数算出的值一致（打断前后的指令衔接精确）。

日志：`results/gold_t_*.txt`（单侧）、`results/soc_eq_t_*.txt`（锁步）、`results/soc_suite_run.txt`（一屏汇总）。

### 2.3 对照组（`soc_eq +inject=<拍>:<字节>`）

| 参数 | 结果 |
|---|---|
| `+inject=200000:0` | 第 200000 拍报不一致：`core.io_hartid: golden=10 dut=00` |
| `+inject=200000:500` | 第 200000 拍报不一致：`mem.io_axi4_0_ar_bits_addr` |

日志：`results/soc_eq_inject_200000_{0,500}.txt`。

## 3. 本轮改动（2026-11-29）

- `sw/t_common.h`：`rnd()` 从 splitmix64 改为 xorshift64。这个核的 `mul` 要 66 拍（乘除走除法器的迭代数据通路），原 `rnd()` 每次两条乘法就是 132 拍，程序耗时的大头在这里。
- `sw/t_alu.c`：272 万拍通过（此前 388 万）；修正 `auipc` 对齐断言（有压缩指令，只保证 2 字节对齐）。
- `sw/t_mem.c`：`overlap` 去掉取模（非 2 的幂的 `%` 编成一串 `mulh`）、期望值增量维护；`big` 缩到 32 KB；283 万拍通过（此前 594 万）。
- `sw/build_sw.sh`：加 `-g`（只加调试信息）。
- `soc_eq.cpp`：`TAIL` 600000 → 50000；抽象命令 `aarsize` 2 → 3（64 位访问走 DATA0 / DATA1，2 只传低 32 位，首次跑 t_dbg 时读到的 a0 只有低半）；新增 `+inject`。
- 新增 `sw/t_dbg.c`、`verify/run_soc_suite.sh`。
- 新增 `verify/reg_load.py`（按 en / rst 把 `pyc_reg` 分成 A / B / D 三类，并与上电全 1 的比对结果交叉核对，输出 `reg_load.txt`）、`verify/run_init.sh`（上电全 1 对照实验）、`verify/gen_a0.py` ＋ `verify/run_init_a0.sh`（把 A 类和 d 恒为常数的寄存器换成常数的归因变体）、`verify/mlir_deadregs.py`（在发射出的 MLIR 里统计使能为字面常量 0 的寄存器）。

## 4. 已知限制

1. 随机激励触达不到的路径（见 1.5）：RAS 更新、sfence 请求、RoCC、FPU、`cease`；本配置无 FPU / RoCC / N 扩展。
2. SoC 级程序没有覆盖：中断（CLINT 定时器 / PLIC）、特权级切换（U / S 态陷阱）、页表与 TLB（`satp`）、`sfence.vma`、`wfi` 被中断唤醒。核级端口级激励在这些引脚上是给过激励的（`activity.txt` 的异常 / 中断计数），但 SoC 级没有把它们连到真实的设备上跑过。
3. 调试模块只走了“挂起 → 抽象命令读写整数寄存器 → 恢复”；断点、单步、`dcsr` 其他位、访问 CSR / FPU 寄存器没有覆盖。
4. `mcycle` / `cycle` 在这个 SoC 里读出为 0（golden 与 DUT 相同），程序无法自计时；只影响测试程序的设计，不是 DUT 的问题。
5. 内部状态比对做了 16 轮 × 20000 拍，比端口级比对（3459 万拍）短；DUT 的 37 位死状态不影响输出，但如果之后要改动逻辑，这些位不受比对约束。
6. 等价性的范围是“给定激励下有界拍数内输出相同”，不是形式等价证明。
7. 第 1 节的“全部一致”以没有初值的寄存器上电为 0 为前提。上电为 1 时，pycc 留成寄存器而 firtool 折成常数的 24 个寄存器会让输出与参考模型不同（1.6）；上电值随机（`+verilator+rand+reset+2`）时两侧各随机各的，不能直接对拍，没有做。

## 5. 复现

```bash
cd /tmp/rk_verify/archive/pycc_rocket_20261127/verify

# 核级（全部比对 + 内部状态 + 对照组；Verilator 产物在 $BUILD，缺省 /tmp/rk_verify/abuild；结果写 ../results）
./run_all.sh
./run_new_seeds.sh            # 新种子 21–50 / 201–204

# 上电全 1（没有初值的寄存器上电为 1）：原始 DUT + 参考模型，再跑归因变体 a0 / a1
bash run_init.sh               # Verilator 产物在 $BUILD_X（缺省 /tmp/rk_verify/abuild_x1）
bash run_init_a0.sh            # 复用上一条编好的参考模型；变体源码在 $BUILD_X/{a0,a1}/
python3 mlir_deadregs.py       # 发射出的 MLIR 里使能恒 0 的寄存器, 写 ../results/mlir_deadregs.txt

# SoC 级
bash sw/build_sw.sh smoke alu mem dbg
GOLD=1 DUT=0 ./build_soc.sh    # soc_gold
GOLD=0 DUT=1 ./build_soc.sh    # soc_dut
GOLD=1 DUT=1 ./build_soc.sh    # soc_eq
bash run_soc_suite.sh          # 单侧自检 + 锁步 + 对照组，日志写 ../results

# 单独跑一个用例
/tmp/rk_verify/socbuild/soc_eq +memhex=t_alu.hex +maxcycles=8000000
/tmp/rk_verify/socbuild/soc_eq +memhex=t_dbg.hex +dbg=50000 +dbg_a1=0xCAFEBABEDEADBEEF
/tmp/rk_verify/socbuild/soc_eq +memhex=t_alu.hex +maxcycles=300000 +inject=200000:0   # 应当报不一致
```

## 6. 目录

| 目录 | 内容 |
|---|---|
| `input/` | `Rocket.sa.fir`、`TestHarness.stripped.fir` |
| `reference/` | firtool 原样输出的 `Rocket.sv` 及子模块、`filelist.f`、`fir_cut.py` |
| `pycc_out/` | `Rocket_cur.v`（DUT）、`Rocket_cur.mlir`、`pycc_verilog.log`、`Rocket_cur.v.stats.json` |
| `runtime/` | pycc 原语单元 `pyc_reg.v`、`pyc_sync_mem.v`、`pyc_fifo.v` 等 |
| `tb/` | 核级测试台与探针 `tb_eq3_*`、`tb_probe_*` |
| `verify/` | 激励生成、比对、状态 / COI / 活动分析脚本，`soc_eq.cpp`，`sw/` 程序 |
| `results/` | 全部日志与本文档 |
