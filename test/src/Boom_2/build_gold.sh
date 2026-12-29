#!/bin/bash
# build_gold.sh — Golden BOOM SoC: BoomTrimHarness.stripped.fir -> firtool -> SystemVerilog -> Verilator C++ -> gold_run
#
# NOTE on the input: this firtool refuses the raw BoomTrimHarness.fir ("printf-encoded verification
# operations ... no longer supported", CIRCT #6970). BoomTrimHarness.stripped.fir is the same
# design with only the printf/assert/assume/cover statements (and the `when` blocks they emptied)
# removed -- 3414 statements, no logic line differs -- so the golden is a valid reference for the
# fir2pyc model, which was emitted from the raw file.
#
# Usage: bash build_gold.sh            (everything under $WORK, default ./gold)
# Env:   WORK   working directory     FIRTOOL   firtool binary     FIR   input .fir     PAR   parallel jobs
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
WORK=${WORK:-$HERE/gold}
FIRTOOL=${FIRTOOL:-/home/zhangzijie/bin/firtool}
FIR=${FIR:-$HERE/BoomTrimHarness.stripped.fir}
PAR=${PAR:-24}
VSRC=/home/zhangzijie/rocket-chip/src/main/resources/vsrc
VROOT=$(cd "$(dirname "$(command -v verilator)")/../share/verilator" && pwd)
mkdir -p "$WORK/sv" "$WORK/tb" "$WORK/obj"

echo "[1/4] firtool  $(date +%T)"
if [ ! -f "$WORK/sv/BoomTrimHarness.sv" ]; then
  ( time "$FIRTOOL" --format=fir --split-verilog -O=debug -o "$WORK/sv" "$FIR" ) 2>&1 | tail -5
fi
ls "$WORK/sv" | wc -l

echo "[2/4] wrapper  $(date +%T)"
GOLD="$WORK/sv" OUT="$WORK/tb" VSRC="$VSRC" /usr/bin/python3 "$HERE/gen_gold_tb.py"

echo "[3/4] verilator  $(date +%T)"
( time verilator --cc -Wno-lint -Wno-fatal --x-initial 0 --top-module SocTop -I"$WORK/tb" -j $PAR \
    --Mdir "$WORK/obj" -f "$WORK/tb/gold.f" --build-jobs $PAR ) > "$WORK/verilator.log" 2>&1 \
  || { grep -E '%Error' -A5 "$WORK/verilator.log" | head -40; exit 1; }
tail -3 "$WORK/verilator.log"

# --cc only emits C++; compile + archive with the generated makefile.
echo "[3b/4] make obj  $(date +%T)"
( time make -C "$WORK/obj" -f VSocTop.mk -j $PAR VM_PREFIX=VSocTop ) > "$WORK/make_obj.log" 2>&1 \
  || { tail -30 "$WORK/make_obj.log"; exit 1; }
tail -3 "$WORK/make_obj.log"

echo "[4/4] link  $(date +%T)"
g++ -O2 -std=c++17 -I"$WORK/obj" -I"$VROOT/include" -I"$VROOT/include/vltstd" "$HERE/gold_run.cpp" \
    "$WORK/obj/VSocTop__ALL.a" "$WORK/obj/libverilated.a" -lvpi -lpthread -latomic -o "$WORK/gold_run"
ls -la "$WORK/gold_run"
echo "done $(date +%T)"
