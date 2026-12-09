#!/bin/sh
# Re-print the fixtures in MLIR generic syntax, which is what the front end reads.
# usage: tools/make_generic_fixtures.sh [firtool]
set -eu
F=${1:-/home/lidongzhe/.local/opt/firtool-1.62.0/bin/firtool}
dir=$(cd "$(dirname "$0")/.." && pwd)/tests/fixtures/firdialect/3.3.0
for f in "$dir"/*.mlir; do
  case "$f" in *.tmp.mlir) continue ;; esac
  "$F" --parse-only --mlir-print-op-generic "$f" -o "$f.tmp.mlir"
  mv "$f.tmp.mlir" "$f"
  echo "generic: $(basename "$f")"
done
