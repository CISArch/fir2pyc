#!/bin/bash
# build_dut_cpp.sh — fir2pyc C++ DUT: BoomTrimHarness.stripped.fir -> (fir2pyc) BoomTrimHarness.mlir
# -> (pycc --emit=cpp) BoomTrimHarness_gen.cpp -> g++ -> o1/soc_run_o1
#
# The pycc C++ backend needs --logic-depth=1024 for BOOM: the deepest combinational cone measures
# 277 levels, which is over the default limit of 32 (pycc then aborts with
# "error: logic depth exceeds limit: depth=43 limit=32"). WNS/TNS stay at 747/0, so nothing is
# retimed; the flag only lifts the guard.
#
# Usage: bash build_dut_cpp.sh [skip-emit] [skip-check] [skip-pycc] [skip-gpp]
#   Pass any of these words to reuse the existing artifact of that stage (skip-check only
#   skips the instance result-type pre-check).
# Env:   FIRTOOL  firtool binary used by fir2pyc        PYCC    pycc binary
#        FIR      input .fir                            F2P     fir2pyc checkout (runs from source)
#        PAR      -j for g++                            OUT     output directory (default ./o1)
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
F2P=${F2P:-/home/zhangzijie/fir2pyc}
FIRTOOL=${FIRTOOL:-/tmp/rcenv/firtool/bin/firtool}
PYCC=${PYCC:-/home/zhangzijie/pyCircuit/.pycircuit_out/toolchain/install/bin/pycc}
PYC_INC=${PYC_INC:-/home/zhangzijie/pyCircuit/include}
FIR=${FIR:-$HERE/BoomTrimHarness.stripped.fir}
PAR=${PAR:-4}
OUT=${OUT:-$HERE/o1}
MLIR=$HERE/BoomTrimHarness.mlir
GEN=$HERE/BoomTrimHarness_gen.cpp
cd "$HERE"
mkdir -p "$OUT"

if [[ " $* " != *" skip-emit "* && " $* " != *" skip-mlir "* ]]; then
  echo "[1/3] fir2pyc emit  $(date +%T)"
  ( time env FIRTOOL="$FIRTOOL" PYTHONPATH="$F2P/src" "$F2P/.venv-f2p/bin/python" -m fir2pyc.cli emit \
        "$FIR" -o "$MLIR" ) > "$OUT/emit.log" 2>&1 || { tail -20 "$OUT/emit.log"; exit 1; }
  tail -2 "$OUT/emit.log"
fi
[ -f "$MLIR" ] || { echo "missing $MLIR"; exit 1; }

# Pre-pycc sanity check: every pyc.instance result type must match its callee signature.
# pycc rejects such MLIR anyway, but this pinpoints the offending instance in seconds instead
# of after a ~1 min parse of a 125 MB file.
if [[ " $* " != *" skip-check "* ]]; then
  echo "[chk] instance result types  $(date +%T)"
  python3 "$HERE/check_instance_result_types.py" "$MLIR" || { echo "result-type check FAILED"; exit 1; }
fi

if [[ " $* " != *" skip-pycc "* ]]; then
  echo "[2/3] pycc --emit=cpp  $(date +%T)"
  ( time "$PYCC" "$MLIR" --emit=cpp --logic-depth=1024 -o "$GEN" ) > "$OUT/pycc_cpp.log" 2>&1 \
    || { tail -20 "$OUT/pycc_cpp.log"; exit 1; }
  grep '^stats:' "$OUT/pycc_cpp.log"; tail -3 "$OUT/pycc_cpp.log"
fi
[ -f "$GEN" ] || { echo "missing $GEN"; exit 1; }

echo "[3/3] g++  $(date +%T)"
( time g++ -O1 -std=c++17 -I"$PYC_INC" -o "$OUT/soc_run_o1" soc_run.cpp ) > "$OUT/build.log" 2>&1 \
  || { tail -30 "$OUT/build.log"; exit 1; }
tail -3 "$OUT/build.log"
ls -la "$OUT/soc_run_o1"
echo "done $(date +%T)"
