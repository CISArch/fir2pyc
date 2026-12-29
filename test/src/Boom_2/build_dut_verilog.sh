#!/bin/bash
# build_dut_verilog.sh — pycc-Verilog cross-check model: BoomTrimHarness.mlir -> pycc --emit=verilog
# -> SocTop wrapper -> Verilator -> dut_verilog/dut_verilog_run
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
W=$HERE/dut_verilog
PYCC=/home/zhangzijie/pyCircuit/.pycircuit_out/toolchain/install/bin/pycc
PYCV=/home/zhangzijie/pyCircuit/runtime/verilog
PAR=${PAR:-8}
VROOT=$(cd "$(dirname "$(command -v verilator)")/../share/verilator" && pwd)
mkdir -p "$W/tb" "$W/obj"
echo "[1/4] pycc verilog  $(date +%T)"
( time $PYCC "$HERE/BoomTrimHarness.mlir" --emit=verilog --logic-depth=1024 -o "$W/BoomTrimHarness.v" ) > "$W/pycc_verilog.log" 2>&1 || { tail -5 "$W/pycc_verilog.log"; exit 1; }
echo "[2/4] wrapper  $(date +%T)"
python3 "$HERE/gen_dut_verilog_tb.py" "$W" "$W/tb" "$PYCV"
echo "[3/4] verilator  $(date +%T)"
( time verilator --cc -Wno-lint -Wno-fatal --x-initial 0 --top-module SocTop -I"$W/tb" -I"$PYCV" -j $PAR \
    --Mdir "$W/obj" -f "$W/tb/dut.f" --build-jobs $PAR ) > "$W/verilator.log" 2>&1 \
  || { grep -E '%Error' -A5 "$W/verilator.log" | head -40; exit 1; }
echo "[3b/4] make obj  $(date +%T)"
( time make -C "$W/obj" -f VSocTop.mk -j $PAR VM_PREFIX=VSocTop ) > "$W/make_obj.log" 2>&1 \
  || { tail -30 "$W/make_obj.log"; exit 1; }
echo "[4/4] link  $(date +%T)"
g++ -O2 -std=c++17 -I"$W/obj" -I"$VROOT/include" -I"$VROOT/include/vltstd" "$HERE/dut_verilog_run.cpp" \
    "$W/obj/VSocTop__ALL.a" "$W/obj/libverilated.a" -lvpi -lpthread -latomic -o "$W/dut_verilog_run" || exit 1
ls -la "$W/dut_verilog_run"
echo "done $(date +%T)"
