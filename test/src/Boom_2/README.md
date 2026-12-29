# BOOM → fir2pyc → pycc: build and run

Lower `BoomTrimHarness` (MediumBOOM on the RocketChip `ExampleRocketSystem` perimeter,
52 MB FIRRTL) with `fir2pyc`, compile it with `pycc`, and compare the result against a
`firtool` → SystemVerilog → Verilator golden model on a bare-metal RISC-V program suite.

## What gets built

| Model | Path | Output |
| --- | --- | --- |
| Golden | `.fir` → `firtool` → SystemVerilog → Verilator | `gold/gold_run` |
| DUT B | `.fir` → `fir2pyc` → MLIR → `pycc --emit=cpp` → `g++ -O1` | `o1/soc_run_o1` |
| DUT A | the same MLIR → `pycc --emit=verilog` → Verilator | `dut_verilog/dut_verilog_run` |

`build_dut_cpp.sh` is the entry point: it is the only stage that runs `fir2pyc`, and it
writes `BoomTrimHarness.mlir` next to itself. `build_dut_verilog.sh` does **not** regenerate
that MLIR, so it must run after `build_dut_cpp.sh`. `build_gold.sh` is independent.

## Prerequisites

The scripts hard-code these paths. Only the ones in the "Override" column read an
environment variable; the rest have to be edited in the script.

| Needed by | Default | Override |
| --- | --- | --- |
| `fir2pyc` checkout (`build_dut_cpp.sh`) | `/home/zhangzijie/fir2pyc` (uses `.venv-f2p/bin/python`) | `F2P` |
| firtool that `fir2pyc` parses with | `/tmp/rcenv/firtool/bin/firtool` | `FIRTOOL` |
| firtool for the golden (`build_gold.sh`) | `/home/zhangzijie/bin/firtool` | `FIRTOOL` |
| `pycc` for the C++ path | `/home/zhangzijie/pyCircuit/.pycircuit_out/toolchain/install/bin/pycc` | `PYCC` |
| pyCircuit headers (`cpp/pyc_sim.hpp` …) | `/home/zhangzijie/pyCircuit/include` | `PYC_INC` |
| `pycc` for the Verilog path (`build_dut_verilog.sh`) | same binary | — (edit the script) |
| pyCircuit Verilog runtime primitives | `/home/zhangzijie/pyCircuit/runtime/verilog` | — (edit the script) |
| rocket-chip Verilog sources (`plusarg_reader.v`, …) | `/home/zhangzijie/rocket-chip/src/main/resources/vsrc` | — (edit the script) |
| Verilator, `g++`, `python3` | on `PATH` | — |

Also required in this directory, and not in git:

- `BoomTrimHarness.stripped.fir` — the input. It is the raw `BoomTrimHarness.fir` with only
  the `printf` / `assert` / `assume` / `cover` statements (and the `when` blocks they
  emptied) removed, because the golden `firtool` rejects them. No logic line differs. Override
  with `FIR=`.
- `sw/<name>.hex` — the program images (see "Program images").

## Build

```bash
cd test/src/Boom_2
bash build_gold.sh          # firtool -> SV -> Verilator         -> gold/gold_run
bash build_dut_cpp.sh       # .fir -> fir2pyc -> pycc --emit=cpp -> o1/soc_run_o1
bash build_dut_verilog.sh   # MLIR -> pycc --emit=verilog        -> dut_verilog/dut_verilog_run
```

Typical wall time on a 32-core machine: golden 1–2 min; `fir2pyc emit` ≈ 5 min,
`pycc --emit=cpp` ≈ 50 s, `g++ -O1` ≈ 25 min; pycc-Verilog + Verilator ≈ 3 min.

`build_dut_cpp.sh` accepts stage-skip words so an existing artefact can be reused:

| Word | Effect |
| --- | --- |
| `skip-emit` | keep the existing `BoomTrimHarness.mlir`, do not run `fir2pyc` |
| `skip-check` | skip the instance result-type pre-check |
| `skip-pycc` | keep the existing `BoomTrimHarness_gen.cpp` |

The script's header also lists `skip-gpp`, but nothing in the body implements it; passing it
has no effect.

`pycc` needs `--logic-depth=1024` for this design: the deepest combinational cone is 277
levels and the default guard is 32. The flag only lifts the guard; nothing is retimed
(WNS 747 / TNS 0). Both `pycc` invocations pass it already.

`check_instance_result_types.py` is a pre-`pycc` sanity check: it verifies that every
`pyc.instance` result type matches its callee signature, so a mismatch is pinpointed in
seconds instead of after `pycc`'s minute-long parse of the 120 MB MLIR.

## Program images

The 14 images are bare-metal RV64 programs (`rv64imac`, `-ffreestanding -nostdlib`) linked
at `0x80000000` with `tohost` at `0x80010000`. `sw/` is a symlink to wherever they are
built; `run_all.sh` reads `$HERE/sw/<name>.hex`.

| Group | Names | Origin |
| --- | --- | --- |
| `t_*` | `t_smoke t_alu t_mem t_dbg` | hand-written tests |
| `b_*` | `towers multiply median vvadd qsort rsort memcpy matmul dhrystone coremark` | riscv-tests `benchmarks` and EEMBC CoreMark, unmodified, with a local bare-metal shim |

Sources and build scripts: `rocket/soc_lockstep/sw/` (`build_sw.sh` for `t_*`,
`benchmarks/build_benchmarks.sh` for `b_*`). They default to
`SWOUT=/tmp/fir2pyc_rocket_soc_lockstep/sw`:

```bash
cd rocket/soc_lockstep/sw
SWOUT=/path/to/sw ./build_sw.sh                 # all t_*
SWOUT=/path/to/sw ./benchmarks/build_benchmarks.sh   # all b_*
ln -s /path/to/sw test/src/Boom_2/sw
```

Image format (`mkhex.py`): Verilog `readmemh`, one 64-bit little-endian word per line, word
index `(addr & 0x0FFFFFFF) >> 3`, `@<index>` to skip gaps. Any program in this format works;
it must write a non-zero value to `tohost` to end the run.

`t_dbg` is **not** a benchmark. It is the companion of a debugger-injection test and spins
until a debugger writes a register, so it never finishes without one. Leave it out of the
DUT B suite (see below).

## Run

All three drivers take the same plusargs:

```
+memhex=<img.hex>              required
+maxcycles=<n>                 default 20000000
+reset_cycles=<n>              default 100
+tohost_word=<n>               default 8192 (= 0x80010000)
+tail=<n>                      cycles to keep running after tohost, default 50000
+sig_words=<n>                 words of main memory to dump, default 0x20000 (1 MB)
+sig_dump=<file>               write the memory dump here
```

Exit code: `0` pass (`tohost == 1`), `2` program failed, `3` timeout, `4` usage error.
A `RESULT:` line on stdout gives status, cycles from reset release to `tohost`, total
cycles, and non-zero word count. The memory dump is the non-zero words of the first
`+sig_words` words of main memory as `<index> <hex>` lines; compare two models with `cmp`.

Keep the default `+tail` of 50000. The dump is taken after those extra cycles so that
write-back caches have flushed their dirty lines to main memory; in an earlier experiment on
this design the `t_mem` dump had not settled at shorter tails.

### One program

```bash
o1/soc_run_o1 +memhex=sw/t_smoke.hex +maxcycles=20000000
```

### The suite

`run_all.sh <runner> <outdir> [plusargs…]` runs every image and writes `<outdir>/<name>.log`
and `<outdir>/summary.tsv` (name, status, cycles, total cycles, non-zero words, kcycles/s,
wall seconds). A literal `{}` in a plusarg is replaced by the program name. `BENCHES=`
overrides the list and `TMO=` the per-program timeout (default 7200 s).

```bash
mkdir -p sig sig_dutc sig_dutv
bash run_all.sh gold/gold_run               results_gold '+sig_dump=sig/gold_{}.sig'
bash run_all.sh dut_verilog/dut_verilog_run results_dutv  '+sig_dump=sig/dut_{}.sig'
BENCHES="t_smoke t_alu t_mem b_towers b_multiply b_median b_vvadd b_qsort b_rsort b_memcpy b_matmul b_dhrystone b_coremark" \
TMO=10800 \
bash run_all.sh o1/soc_run_o1               results_dutc '+sig_dump=sig_dutc/dut_{}.sig'
```

The golden and DUT A take about 10 min each for all 14 images. DUT B runs at roughly
0.6 kcycles/s — about 50–70× slower than Verilator — so its 13 programs take about 3 h,
and `t_dbg` is left out because confirming its timeout would take about 9 h.

`compare.sh [gold_results] [dut_results] [sig_dir]` prints one line per program: status on
both sides, cycles, non-zero words, throughput, and whether `sig_dir/gold_<name>.sig` and
`sig_dir/dut_<name>.sig` are byte-identical. The drivers keep only the first `+sig_dump`, so
run the golden dump into `sig/` and copy the `gold_*.sig` files into the DUT signature
directories:

```bash
cp sig/gold_*.sig sig_dutc/; cp sig/gold_*.sig sig_dutv/
bash compare.sh results_gold results_dutv  sig_dutv
bash compare.sh results_gold results_dutc sig_dutc
```

## Files

| File | Purpose |
| --- | --- |
| `build_dut_cpp.sh` | entry point: `.fir` → `fir2pyc` → `pycc --emit=cpp` → `g++` → `o1/soc_run_o1` |
| `build_dut_verilog.sh` | the same MLIR → `pycc --emit=verilog` → Verilator → `dut_verilog/dut_verilog_run` |
| `build_gold.sh` | `.fir` → `firtool` → Verilator → `gold/gold_run` |
| `gen_gold_tb.py`, `gen_dut_verilog_tb.py` | write the `SocTop.sv` wrapper (loads the image into main memory) and the Verilator filelist |
| `gold_run.cpp`, `dut_verilog_run.cpp`, `soc_run.cpp` | simulation drivers, one per model |
| `check_instance_result_types.py` | pre-`pycc` check: instance result types vs. callee signatures |
| `run_all.sh`, `compare.sh` | run the suite on one model; build the comparison table |

Everything else in this directory is generated and can be deleted: `BoomTrimHarness.mlir`,
`BoomTrimHarness_gen.cpp`, `BoomTrimHarness.v`, `gold/`, `dut_verilog/`, `o1/`, and the
`results_*` / `sig*` output directories.
