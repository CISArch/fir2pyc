#!/bin/bash
# compare.sh — build the golden-vs-fir2pyc comparison report from results_gold/ and results_dut/.
#
# For every benchmark: pass/fail on both sides, cycles after reset release to tohost, non-zero
# main-memory words, wall time, throughput; then a memory-signature diff where both sides dumped one.
# Usage: bash compare.sh [results_gold] [results_dut] [sig_dir]
set -uo pipefail
G=${1:-results_gold}; D=${2:-results_dut}; S=${3:-sig}
HERE=$(cd "$(dirname "$0")" && pwd)
cd "$HERE"
printf "%-12s | %-6s %-6s | %12s %12s %4s | %8s %8s %4s | %9s %9s | %s\n" bench gold dut cyc_gold cyc_dut Δ nz_gold nz_dut Δ kcps_gold kcps_dut memsig
printf -- "-------------|----------------|------------------------------|----------------------|-------------------|--------\n"
for b in t_smoke t_alu t_mem t_dbg b_towers b_multiply b_median b_vvadd b_qsort b_rsort b_memcpy b_matmul b_dhrystone b_coremark; do
  gr=$(grep -P "^$b\t" "$G/summary.tsv" 2>/dev/null); dr=$(grep -P "^$b\t" "$D/summary.tsv" 2>/dev/null)
  gs=$(echo "$gr" | cut -f2); ds=$(echo "$dr" | cut -f2)
  gc=$(echo "$gr" | cut -f3); dc=$(echo "$dr" | cut -f3)
  gn=$(echo "$gr" | cut -f5); dn=$(echo "$dr" | cut -f5)
  gk=$(echo "$gr" | cut -f6); dk=$(echo "$dr" | cut -f6)
  [ -z "$gs" ] && gs=-; [ -z "$ds" ] && ds=-
  [ -z "$gc" ] && gc=-; [ -z "$dc" ] && dc=-
  [ -z "$gn" ] && gn=-; [ -z "$dn" ] && dn=-
  [ -z "$gk" ] && gk=-; [ -z "$dk" ] && dk=-
  # "n/a" when neither side reached tohost (e.g. t_dbg, a debug-loop image that times out on every model).
  if [ "$gc" = "-" ] || [ -z "$gc" ] || [ "$dc" = "-" ] || [ -z "$dc" ]; then cyc=n/a
  elif [ "$gc" = "$dc" ]; then cyc="="; else cyc="≠"; fi
  if [ "$gn" = "-" ] || [ -z "$gn" ] || [ "$dn" = "-" ] || [ -z "$dn" ]; then nz=n/a
  elif [ "$gn" = "$dn" ]; then nz="="; else nz="≠"; fi
  if [ -f "$S/gold_$b.sig" ] && [ -f "$S/dut_$b.sig" ]; then
    if cmp -s "$S/gold_$b.sig" "$S/dut_$b.sig"; then ms="IDENTICAL($(wc -l < "$S/gold_$b.sig")w)"; else ms="DIFF($(diff "$S/gold_$b.sig" "$S/dut_$b.sig" | grep -c '^[<>]') lines)"; fi
  else ms="-"; fi
  printf "%-12s | %-6s %-6s | %12s %12s %4s | %8s %8s %4s | %9s %9s | %s\n" "$b" "$gs" "$ds" "$gc" "$dc" "$cyc" "$gn" "$dn" "$nz" "$gk" "$dk" "$ms"
done
