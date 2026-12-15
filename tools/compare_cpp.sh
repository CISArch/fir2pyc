#!/bin/sh
# Compare pycc --emit=cpp output of two pyc MLIR inputs.
# usage: tools/compare_cpp.sh <a.mlir> <b.mlir> [pycc]
set -eu
PYCC=${3:-/home/lidongzhe/pycircuit-workspace/pyCircuit-tmp-rocket/.pycircuit_out/toolchain/build/bin/pycc}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
"$PYCC" "$1" --emit=cpp -o "$tmp/a.cpp" >"$tmp/a.log" 2>&1 || { echo "pycc failed on $1"; cat "$tmp/a.log"; exit 2; }
"$PYCC" "$2" --emit=cpp -o "$tmp/b.cpp" >"$tmp/b.log" 2>&1 || { echo "pycc failed on $2"; cat "$tmp/b.log"; exit 2; }
if cmp -s "$tmp/a.cpp" "$tmp/b.cpp"; then
  echo "IDENTICAL $(wc -c <"$tmp/a.cpp") bytes"
else
  echo "DIFF"
  diff "$tmp/a.cpp" "$tmp/b.cpp" | head -n 40
  exit 1
fi
