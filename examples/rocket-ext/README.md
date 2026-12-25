# Rocket extmodule black boxes for pyc

C++/Verilog implementations of the three extmodule kinds in the Rocket
TestHarness, matching the pyc.ext_module ABI merged as pyCircuit #104.

## Symbols and ports

- plusarg_tilelink_timeout: () -> i32
- plusarg_max_core_cycles: () -> i32
- EICG_wrapper: (!pyc.clock, i1, i1) -> !pyc.clock
  (in, test_en, en) -> out
- SimDTM: (!pyc.clock, i1, i1, i1, i32, i2) -> (i1, i7, i32, i2, i1, i32)
  (clk, reset, debug_req_ready, debug_resp_valid,
   debug_resp_bits_data, debug_resp_bits_resp) ->
  (debug_req_valid, debug_req_bits_addr, debug_req_bits_data,
   debug_req_bits_op, debug_resp_ready, exit)

fir2pyc coalesces all plusarg_reader extmodules by FORMAT, so the 71
plusarg readers in Rocket reduce to two symbols.

## Behavior

- plusarg readers read a simulator plusarg from /proc/self/cmdline
  (+tilelink_timeout=N / +max_core_cycles=N), or the environment variable
  PYC_PLUSARG_TILELINK_TIMEOUT / PYC_PLUSARG_MAX_CORE_CYCLES; default 0.
- EICG_wrapper is a combinational clock gate: out = in & (en | test_en).
  A real ICG is latch-based; this model is for simulation with a stable en.
- SimDTM is an idle DTM: it never issues a DMI request, always accepts a
  response, and drives exit=0. A functional JTAG/DPI DTM is future work.

## Build and smoke test

  F2P=<fir2pyc 根目录>
  PYC=<pyCircuit 安装目录>          # 含 bin/pycc、bin/pyc-opt、include/、runtime/
  D=$F2P/examples/rocket-ext
  OUT=<临时输出目录>

  PYTHONPATH=$F2P/src python3 -m fir2pyc.cli emit extsyn.fir --top E -o $OUT/extsyn.mlir
  $PYC/bin/pyc-opt $OUT/extsyn.mlir -o /dev/null
  $PYC/bin/pycc $OUT/extsyn.mlir --emit=cpp -o $OUT/extsyn.cpp
  $PYC/bin/pycc $OUT/extsyn.mlir --emit=verilog -o $OUT/extsyn.v

  g++ -std=c++20 -O0 -I $D/cpp -I $PYC/include -I $OUT $OUT/extsyn_tb.cpp -o $OUT/extsyn_tb
  PYC_PLUSARG_TILELINK_TIMEOUT=42 $OUT/extsyn_tb

  verilator --lint-only -Wno-fatal -I$PYC/include/verilog $OUT/extsyn.v $D/verilog/plusarg_tilelink_timeout.v $D/verilog/EICG_wrapper.v $D/verilog/SimDTM.v --top-module E

## Example input

See extsyn.fir in this directory.
