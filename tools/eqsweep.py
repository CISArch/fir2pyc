#!/usr/bin/env python3
"""Full leaf-module equivalence sweep: evalfir golden vs pycc C++ model.

Runs `fir2pyc check` on every leaf module of a .fir (non-extmodule, no
Inst/MemDecl/MemPort anywhere in the body, When blocks included -- the same
leaf rule the 2026-11 sweeps used) and tabulates verdicts.

  python3 tools/eqsweep.py <file.fir> --out <dir> [--jobs 16]
                            [--cycles 20] [--seed 1] [--only NAME_SUBSTR]

Verdict per leaf, from the check exit code:
  MATCH         exit 0
  MISMATCH      exit 1  (output differs from the reference)
  pycc-error    exit 2  (pycc / g++ / driver failure)
  golden-skip   exit 3  (evalfir cannot model it) or a LowerError from emit
  inconclusive  exit 5  (a model did not compile or run within its limit;
                        nothing was compared -- NOT a mismatch)
  timeout       killed after --timeout seconds
  exit-N        any other exit code (e.g. exit-15 when the sweep itself was
                wrapped in `timeout`); look at wd_<module>/check.log

Writes <out>/results.tsv (module, verdict, seconds, detail) and prints a
summary.  Each leaf's artifacts land in <out>/wd_<module>/.

`--mem` sweeps the OTHER leaf kind instead: modules that have a MemDecl but no
Inst.  The evalfir golden refuses those ("leaf-only evaluator: ... has
MemDecl"), so the default sweep never touches them -- yet they are exactly the
modules whose memories become pyc.async_mem_nm.  With `--mem` each one is
checked with `check --vs reg-bank`: the same module lowered a second time with
every memory forced into a bank of registers is the reference, and every output
leaf is compared cycle by cycle.

Read the non-MATCH verdicts carefully, they do not all mean the same thing:

  MISMATCH      the two lowerings really disagree.  Check WHICH side is wrong
                before blaming async_mem_nm: on the 2026-12-10 BOOM sweep the
                first mismatches were a read-mux bug in the register-bank
                lowering (non-power-of-two depths returned entry 0 for
                out-of-range reads), not in async_mem_nm.  And check the
                BINARY, not only the source: the six TageTable mismatches of
                that sweep were GCC 11 miscompiling the reference model's
                wide `concat` at -O2 (see eqcheck._runner_compile_command);
                with the same source built correctly they matched.
  pycc-error    a model did not compile.  The register-bank reference is far
                bigger than the candidate and is usually the one that fails.
  inconclusive  a model did not compile/run within the limit (reference
                models with ~8000 registers: Rob, BIMBranchPredictorBank).
                Nothing was compared.  These modules remain UNVERIFIED.
  check-crash   `check` itself died of a Python exception before comparing
                anything.  A tool problem, never a design difference.
  timeout / exit-N  the whole check was killed (e.g. AXI4RAM, 2 Gbit: a
                register bank of it is not buildable this way).

So a sweep summary of "88 MATCH, 5 MISMATCH, 6 pycc-error, 3 timeouts" means
88 verified, 5 real differences to investigate, and 9 NOT verified at all --
never report it as 88 pass / 14 fail.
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

from fir2pyc.eqcheck import _run_killing_group  # noqa: E402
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


def _has_inst(stmts) -> bool:
    for st in stmts:
        if isinstance(st, Inst):
            return True
        if isinstance(st, When):
            if _has_inst(st.then):
                return True
            if st.els and _has_inst(st.els):
                return True
    return False


def memory_modules(fir: str) -> list[str]:
    """Modules with a MemDecl/MemPort and no Inst: the leaf kind the golden
    evaluator refuses, so `check` must be run on them with --vs reg-bank."""
    circuit = parse_fir_file(fir)
    return [m.name for m in circuit.modules.values()
            if not m.ext and _has_inst_or_mem(m.body) and not _has_inst(m.body)]


VERDICT = {0: "MATCH", 1: "MISMATCH", 2: "pycc-error", 3: "golden-skip",
           5: "inconclusive"}


def _classify(rc: int | None, log: Path) -> str:
    """Verdict for one check from its exit code.

    Exit 1 means the two models disagreed -- UNLESS the check died of a
    Python exception before it compared anything.  A crash also exits 1, and
    counted as MISMATCH it sends somebody hunting a design bug that does not
    exist (a `NameError` from a half-edited eqcheck.py showed up in a sweep as
    one more mismatching memory).  Such a run is `check-crash`: nothing was
    compared.
    """
    if rc is None:
        return "timeout"
    if rc == 1 and _crashed(log):
        return "check-crash"
    return VERDICT.get(rc, f"exit{rc}")


def _crashed(log: Path) -> bool:
    try:
        text = log.read_text(errors="replace")
    except OSError:
        return False
    return "Traceback (most recent call last)" in text

LAST_LINE = ("import re,sys\n"
             "t=open(sys.argv[1],errors='replace').read()\n"
             "ls=[l for l in t.splitlines() if l.strip()]\n"
             "print(ls[-1][:160] if ls else '')\n")


def run_one(fir: str, mod: str, out: Path, cycles: int, seed: int,
            timeout: int, pycc: str | None, mem: bool = False) -> tuple:
    wd = out / f"wd_{mod}"
    wd.mkdir(parents=True, exist_ok=True)
    log = wd / "check.log"
    env = dict(os.environ)
    if pycc:
        env["PYCC"] = pycc
    cmd = [sys.executable, "-m", "src.fir2pyc.cli", "check", fir,
           "--module", mod, "--cycles", str(cycles), "--seed", str(seed),
           "--max-print", "12", "--workdir", str(wd)]
    if mem:
        cmd += ["--vs", "reg-bank"]
    t0 = time.time()
    with open(log, "w") as fh:
        fh.write("$ " + " ".join(cmd) + "\n")
        fh.flush()
        try:
            p = _run_killing_group(cmd, timeout, cwd=ROOT, stdout=fh,
                                   stderr=subprocess.STDOUT, env=env)
            rc = p.returncode
        except subprocess.TimeoutExpired:
            rc = None
    secs = round(time.time() - t0, 1)
    if rc is None:
        return mod, "timeout", secs, f">{timeout}s"
    verdict = _classify(rc, log)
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
    ap.add_argument("--mem", action="store_true",
                    help="sweep the memory-bearing leaf modules instead "
                         "(check --vs reg-bank: register bank is the "
                         "reference, async_mem_nm the candidate)")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    names = memory_modules(a.fir) if a.mem else leaf_modules(a.fir)
    if a.only:
        names = [n for n in names if a.only in n]
    kind = "memory leaves (--vs reg-bank)" if a.mem else "leaves"
    print(f"{len(names)} {kind}, jobs={a.jobs}, cycles={a.cycles}, "
          f"seed={a.seed}", flush=True)

    t0 = time.time()
    rows = []
    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        futs = [ex.submit(run_one, a.fir, n, out, a.cycles, a.seed, a.timeout,
                          a.pycc, a.mem) for n in names]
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
    print(f"\n=== {len(rows)} {kind} in {round(time.time() - t0)}s ===")
    for v, n in c.most_common():
        print(f"  {v:12s} {n}")
    print(f"results: {out / 'results.tsv'}")
    return 0 if c.get("MISMATCH", 0) == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
