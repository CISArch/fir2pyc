#!/usr/bin/env python3
"""Full leaf-module equivalence sweep: evalfir golden vs pycc C++ model.

Runs `fir2pyc check` on every leaf module of a .fir (non-extmodule, no
Inst/MemDecl/MemPort anywhere in the body, When blocks included -- the same
leaf rule the 2026-11 sweeps used) and tabulates verdicts.

  python3 tools/eqsweep.py <file.fir> --out <dir> [--jobs 16]
                            [--cycles 20] [--seed 1] [--only NAME_SUBSTR]

Verdict per leaf, from the check exit code:
  MATCH       exit 0
  MISMATCH    exit 1  (output differs from golden)
  pycc-error  exit 2  (pycc / g++ / driver failure)
  golden-skip exit 3  (evalfir cannot model it) or a LowerError from emit
  timeout     killed after --timeout seconds

Writes <out>/results.tsv (module, verdict, seconds, detail) and prints a
summary.  Each leaf's artifacts land in <out>/wd_<module>/.
"""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fir2pyc.fir_parser import Inst, MemDecl, MemPort, When, parse_fir_file  # noqa: E402


def _has_inst_or_mem(stmts) -> bool:
    for st in stmts:
        if isinstance(st, (Inst, MemDecl, MemPort)):
            return True
        if isinstance(st, When):
            if _has_inst_or_mem(st.then):
                return True
            if st.els and _has_inst_or_mem(st.els):
                return True
    return False


def leaf_modules(fir: str) -> list[str]:
    circuit = parse_fir_file(fir)
    return [m.name for m in circuit.modules.values()
            if not m.ext and not _has_inst_or_mem(m.body)]


VERDICT = {0: "MATCH", 1: "MISMATCH", 2: "pycc-error", 3: "golden-skip"}

LAST_LINE = ("import re,sys\n"
             "t=open(sys.argv[1],errors='replace').read()\n"
             "ls=[l for l in t.splitlines() if l.strip()]\n"
             "print(ls[-1][:160] if ls else '')\n")


def run_one(fir: str, mod: str, out: Path, cycles: int, seed: int,
            timeout: int, pycc: str | None) -> tuple:
    wd = out / f"wd_{mod}"
    wd.mkdir(parents=True, exist_ok=True)
    log = wd / "check.log"
    env = dict(os.environ)
    if pycc:
        env["PYCC"] = pycc
    cmd = [sys.executable, "-m", "src.fir2pyc.cli", "check", fir,
           "--module", mod, "--cycles", str(cycles), "--seed", str(seed),
           "--max-print", "12", "--workdir", str(wd)]
    t0 = time.time()
    with open(log, "w") as fh:
        fh.write("$ " + " ".join(cmd) + "\n")
        fh.flush()
        try:
            p = subprocess.run(cmd, cwd=ROOT, stdout=fh, stderr=subprocess.STDOUT,
                               env=env, timeout=timeout)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            rc = None
    secs = round(time.time() - t0, 1)
    if rc is None:
        return mod, "timeout", secs, f">{timeout}s"
    verdict = VERDICT.get(rc, f"exit{rc}")
    detail = subprocess.run([sys.executable, "-c", LAST_LINE, str(log)],
                            capture_output=True, text=True).stdout.strip()
    return mod, verdict, secs, detail


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("fir")
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=16)
    ap.add_argument("--cycles", type=int, default=20)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--only", help="substring filter on module names")
    ap.add_argument("--pycc", help="pycc path (default: eqcheck's resolution)")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    names = leaf_modules(a.fir)
    if a.only:
        names = [n for n in names if a.only in n]
    print(f"{len(names)} leaf modules, jobs={a.jobs}, cycles={a.cycles}, "
          f"seed={a.seed}", flush=True)

    t0 = time.time()
    rows = []
    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        futs = [ex.submit(run_one, a.fir, n, out, a.cycles, a.seed, a.timeout,
                          a.pycc) for n in names]
        for i, f in enumerate(cf.as_completed(futs), 1):
            rows.append(f.result())
            mod, verdict, secs, _ = rows[-1]
            print(f"[{i}/{len(names)}] {verdict:12s} {secs:7.1f}s  {mod}",
                  flush=True)

    rows.sort(key=lambda r: (r[1], r[0]))
    with open(out / "results.tsv", "w") as fh:
        fh.write("module\tverdict\tseconds\tdetail\n")
        for mod, verdict, secs, detail in rows:
            fh.write(f"{mod}\t{verdict}\t{secs}\t{detail}\n")

    from collections import Counter
    c = Counter(v for _m, v, _s, _d in rows)
    print(f"\n=== {len(rows)} leaves in {round(time.time() - t0)}s ===")
    for v, n in c.most_common():
        print(f"  {v:12s} {n}")
    print(f"results: {out / 'results.tsv'}")
    return 0 if c.get("MISMATCH", 0) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
