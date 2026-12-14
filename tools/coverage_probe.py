#!/usr/bin/env python3
"""Does a longer random run reach states a 200-cycle run does not?

For each leaf module: drive the evalfir golden with the SAME uniform random
stimulus `check` uses (same generator, same seed), for N cycles, and watch
every register of the module.  Report, per module, how much of what was
reached in the long run had already been reached in the first 200 cycles:

  reg_flip     distinct registers that CHANGED VALUE at least once
  reg_val      distinct (register, value) pairs seen        -- state richness
  out_val      distinct (output leaf, value) pairs seen      -- observed behaviour

`new@200->N` is the count first seen AFTER cycle 200: what a longer run adds.

Read the numbers with these limits in mind:

- A register is "flipped" the moment it leaves its reset value, so on a
  module where every register is written every cycle `flip@200 == flip@N` and
  `new` is 0 even though the VALUES keep changing.  `reg_val` / `out_val` are
  the informative columns for such modules; `new` for those is dominated by
  data bits: a 64-bit data register fed with uniform random input yields a new
  (reg, value) pair on every cycle, so `new` counts input entropy, not new
  control behaviour.
- Nothing here is normalised by what is reachable, and two runs of different
  length are NOT independent samples: nothing shows whether a 200-cycle run
  with a different seed would have reached the same states.  More cycles and
  more seeds are both ways to buy samples; this tool does not compare them.
- Costs one evalfir golden cycle per cycle: 110-260 ms per cycle on the large
  BOOM leaves, so 5000 cycles is 10-25 minutes PER MODULE and the default
  timeout of a foreground shell is shorter than that.  Run one module at a
  time, or a few, under nohup / background.
- evalfir refuses modules with a MemDecl or an Inst, so memory leaves cannot
  be probed (they are the `--vs reg-bank` population of eqsweep --mem).

This is a COVERAGE probe, not an equivalence check: it says whether a long
random run exercises more of the design than a short one.  It cannot say
whether either run would catch a bug.

  python3 -u tools/coverage_probe.py <fir> <module>[,<module>...] [--cycles 5000] [--cut 200] [--seed 7]
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fir2pyc.cli import run_with_big_stack  # noqa: E402
from fir2pyc.eqcheck import _collect_interface, _gen_stimulus  # noqa: E402
from fir2pyc.evalfir import EvalError, ModuleEval  # noqa: E402
from fir2pyc.fir_parser import parse_fir_file  # noqa: E402


def probe(me: ModuleEval, in_leaves, out_leaves, cycles: int,
          seed: int, cut: int):
    """Run `cycles` golden cycles; return reach counts at `cut` and at the end."""
    stim = _gen_stimulus(in_leaves, cycles, seed, None)
    reg_keys = list(me.reg_meta)
    prev = dict(me.regs)
    reg_flip, reg_val, out_val = set(), set(), set()
    seen_flip_cut, seen_val_cut, seen_out_cut = 0, 0, 0
    for i, ins in enumerate(stim):
        outs = me.reset_cycle(ins) if i == 0 else me.cycle(ins)
        for k in reg_keys:
            v = me.regs.get(k, 0)
            if prev.get(k, 0) != v:
                reg_flip.add(k)
            prev[k] = v
            reg_val.add((k, v))
        for key, _w in out_leaves:
            out_val.add((key, outs.get(key, 0)))
        if i + 1 == cut:
            seen_flip_cut, seen_val_cut, seen_out_cut = len(reg_flip), len(reg_val), len(out_val)
    return {
        "n_reg": len(reg_keys),
        "n_out": len(out_leaves),
        "reg_flip": len(reg_flip), "reg_flip@cut": seen_flip_cut,
        "reg_val": len(reg_val), "reg_val@cut": seen_val_cut,
        "out_val": len(out_val), "out_val@cut": seen_out_cut,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("fir")
    ap.add_argument("modules")
    ap.add_argument("--cycles", type=int, default=5000)
    ap.add_argument("--cut", type=int, default=200)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args()
    names = [n for n in a.modules.split(",") if n]

    circuit = run_with_big_stack(lambda: parse_fir_file(a.fir))
    print(f"{'module':28s} {'regs':>5s} {'flip@200':>8s} {'flip@N':>7s} {'new':>5s} "
          f"{'(reg,val)@200':>13s} {'@N':>7s} {'new':>6s} {'(out,val)@200':>13s} {'@N':>7s} {'new':>6s} {'sec':>6s}")
    for n in names:
        if n not in circuit.modules:
            print(f"{n:28s} (not found)")
            continue
        mod = circuit.modules[n]
        in_leaves, out_leaves = _collect_interface(mod)
        t0 = time.time()
        try:
            me = ModuleEval(circuit, mod)
        except EvalError as exc:  # the golden refuses this leaf (Inst / MemDecl)
            print(f"{n:28s} (golden cannot model: {str(exc)[:70]})")
            continue
        # A failure BELOW is a bug in this probe, not a property of the module:
        # let it raise instead of reporting it as "cannot model".
        r = probe(me, in_leaves, out_leaves, a.cycles, a.seed, a.cut)
        dt = time.time() - t0
        nf = r["reg_flip"] - r["reg_flip@cut"]
        nv = r["reg_val"] - r["reg_val@cut"]
        no = r["out_val"] - r["out_val@cut"]
        print(f"{n:28s} {r['n_reg']:5d} {r['reg_flip@cut']:8d} {r['reg_flip']:7d} {nf:5d} "
              f"{r['reg_val@cut']:13d} {r['reg_val']:7d} {nv:6d} "
              f"{r['out_val@cut']:13d} {r['out_val']:7d} {no:6d} {dt:6.1f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
