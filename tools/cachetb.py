#!/usr/bin/env python3
"""Rebuild and run the BOOM DCache / ICache functional testbenches.

  python3 tools/cachetb.py [--only dcache|probe|icache] [--seeds N...] [--keep]

Three testbenches, under BOOM/dcache and BOOM/icache:

  dcache   tb_dcache.cpp   BoomNonBlockingDCache, LSU access path
  probe    tb_probe.cpp    BoomNonBlockingDCache, TileLink probe path
  icache   tb_icache.cpp   ICache, refill path

Each checks a whole cache module against a golden model written into the
testbench itself (tb_probe: a shadow directory of per-line permission states
after rocket-chip's ClientMetadata).  That makes them the only end-to-end
FUNCTIONAL evidence for BOOM's cache modules: every `cli check` compares two
lowerings of the same module with each other, these compare the model against
an independent specification.  They are not derivable from anything else here
-- the golden models are hand-written C++.

A testbench `#include`s the model's generated C++ ("gen.cpp") and, for the
dcache ones, "dcache_inputs.inc" (one line per input port, generated from
gen.cpp).  So the model must be regenerated with the CURRENT fir2pyc whenever
the lowerer changes: a result recorded next to an old gen.cpp says nothing
about the current code.  This script regenerates it in a scratch directory and
never touches the files under BOOM/ (--keep leaves the scratch dir around).

Runners are compiled with the same flags `fir2pyc check` uses (-O1 in the
defaults below, plus -fno-ipa-sra where the compiler has it): at -O2 GCC 11
miscompiles the runtime library's wide `concat`, which silently turns stored
ones into zeros in a model with thousands of registers.

Verdict per run:
  PASS         exit 0 and the last output line starts with "PASS:"
  FAIL         the last output line starts with "FAIL:" -- a golden check
               failed; this is a real finding
  BUILD-ERROR  emit, pycc or the compile failed, or the generated ports no
               longer match dcache_inputs.inc.  NOTHING was checked.
  CRASH        the testbench died without a verdict line.  NOTHING was
               verified.
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))   # the package lives in src/ (same as eqsweep.py)

from fir2pyc.eqcheck import (  # noqa: E402
    DEFAULT_PYCC, _no_ipa_sra_flag, _run_killing_group,
)

DEFAULT_FIR = Path(os.environ.get(
    "FIR2PYC_BOOM_FIR",
    "/home/zhangzijie/pyCircuit/designs/Boom-pyc/generated-fir"
    "/BoomTrimHarness.fir"))

# name -> (directory under BOOM/, top module, testbench source)
BENCHES = {
    "dcache": ("dcache", "BoomNonBlockingDCache", "tb_dcache.cpp"),
    "probe": ("dcache", "BoomNonBlockingDCache", "tb_probe.cpp"),
    "icache": ("icache", "ICache", "tb_icache.cpp"),
}
DEFAULT_SEEDS = (1, 2, 3, 4, 5, 6, 7, 8)   # tb_probe seeds (argv[2])


def _last_line(text: str) -> str:
    lines = [ln for ln in text.splitlines() if ln.strip()]
    return lines[-1] if lines else ""


def _verdict(rc: int, out: str) -> str:
    last = _last_line(out)
    if last.startswith("FAIL:"):
        return "FAIL"
    if rc == 0 and last.startswith("PASS:"):
        return "PASS"
    return "CRASH"


def _locate_pycc() -> tuple[Path, Path]:
    """(pycc, include dir).  Resolved the way eqcheck does it."""
    pycc = Path(os.environ.get("PYCC", DEFAULT_PYCC)).resolve()
    if not pycc.exists():
        raise SystemExit(f"pycc not found: {pycc} (set $PYCC or $PYCIRCUIT_ROOT)")
    include = pycc.parents[1] / "include"
    if not include.is_dir():
        raise SystemExit(f"no include/ next to pycc: expected {include}")
    return pycc, include


def _compile_command(include: Path, workdir: Path, src: Path, exe: Path) -> list[str]:
    compiler = os.environ.get("FIR2PYC_CXX", "c++")
    flags = os.environ.get("FIR2PYC_CXXFLAGS")
    if flags is not None:
        cxxflags = flags.split()
    else:
        # -O1, not -O2: the model has thousands of registers and the runtime
        # library's wide concat is what GCC 11's IPA-SRA gets wrong at -O2.
        cxxflags = ["-O1", _no_ipa_sra_flag(compiler), "-std=c++20",
                    "-ftemplate-depth=65536"]
        cxxflags = [f for f in cxxflags if f]
    return [compiler, *cxxflags, "-I", str(include), "-I", str(workdir),
            str(src), "-o", str(exe)]


def _check_inputs_inc(gen_cpp: Path, inc: Path) -> str | None:
    """Is `inc` (one `d.<port> = ...` per input port) still in step with the
    generated model?  Returns a description of the first problem, or None."""
    text = gen_cpp.read_text(errors="replace")
    members = set(re.findall(r"pyc::cpp::Wire<\d+> (\w+)\{\};", text))
    driven = set(re.findall(r"^\s*d\.(\w+) = ", inc.read_text(errors="replace"),
                            re.MULTILINE))
    missing = sorted(driven - members)
    if missing:
        return (f"dcache_inputs.inc drives ports that the regenerated model no "
                f"longer has: {missing[:8]}")
    return None


def build_model(top: str, workdir: Path, log) -> bool:
    """Lower `top` with the current code and pycc it into workdir/gen.cpp."""
    fir = DEFAULT_FIR
    if not fir.exists():
        log(f"  input not found: {fir}")
        return False
    r = subprocess.run([sys.executable, "-m", "src.fir2pyc.cli", "emit", str(fir),
                        "--top", top, "-o", str(workdir / "model.mlir")],
                       cwd=ROOT, capture_output=True, text=True, timeout=3600)
    if r.returncode != 0:
        log(f"  emit failed (exit {r.returncode}): {_last_line(r.stdout + r.stderr)}")
        return False
    pycc, include = _locate_pycc()
    try:
        r = _run_killing_group([str(pycc), str(workdir / "model.mlir"),
                                "--emit=cpp", "--logic-depth", "1024",
                                "-o", str(workdir / "gen.cpp")],
                               1800, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        log("  pycc timed out (1800s)")
        return False
    if r.returncode != 0:
        log(f"  pycc failed (exit {r.returncode}): {_last_line(r.stderr)}")
        return False
    return True


def compile_tb(name: str, workdir: Path, log) -> Path | None:
    src_dir_name, _top, tb_file = BENCHES[name]
    src_dir = ROOT / "BOOM" / src_dir_name
    src = src_dir / tb_file
    if not src.exists():
        log(f"  testbench source missing: {src}")
        return None

    # The testbench includes "gen.cpp" from its own directory, so the source
    # is copied next to the regenerated model; dcache_inputs.inc comes along.
    tb = workdir / tb_file
    shutil.copyfile(src, tb)
    inc = src_dir / "dcache_inputs.inc"
    if inc.exists():
        shutil.copyfile(inc, workdir / inc.name)
        problem = _check_inputs_inc(workdir / "gen.cpp", inc)
        if problem:
            log(f"  {problem} -- regenerate dcache_inputs.inc from gen.cpp")
            return None

    pycc, include = _locate_pycc()
    exe = workdir / f"tb_{name}"
    try:
        r = _run_killing_group(_compile_command(include, workdir, tb, exe),
                               3600, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        log("  compile timed out (3600s)")
        return None
    if r.returncode != 0:
        tail = "\n".join(r.stderr.splitlines()[-15:])
        log(f"  compile failed (exit {r.returncode}):\n{tail}")
        return None
    return exe


def run_exe(name: str, exe: Path, seed: int | None, workdir: Path, log) -> tuple[str, str]:
    argv = [str(exe)]
    if name == "probe":
        # argv[1] only switches verbosity on; the seed is argv[2].
        argv += ["q", str(seed)]
    try:
        r = _run_killing_group(argv, 1800, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        log("  testbench timed out (1800s)")
        return "CRASH", "testbench timed out"
    out = r.stdout + r.stderr
    (workdir / f"out_{name}_{seed if seed is not None else 0}.txt").write_text(out)
    last = _last_line(out)
    log(f"  exit={r.returncode}  {last[:150]}")
    return _verdict(r.returncode, out), last


TOPS = ("BoomNonBlockingDCache", "ICache")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--only", choices=sorted(BENCHES), action="append",
                    help="run just these testbenches (repeatable)")
    ap.add_argument("--seeds", type=int, nargs="+", default=list(DEFAULT_SEEDS),
                    help=f"tb_probe seeds (default: {list(DEFAULT_SEEDS)})")
    ap.add_argument("--keep", action="store_true",
                    help="keep the scratch directory (default: removed)")
    a = ap.parse_args()

    names = a.only or list(BENCHES)
    counts: dict[str, int] = {}

    def bump(verdict: str) -> None:
        counts[verdict] = counts.get(verdict, 0) + 1

    # One scratch directory per top module: the dcache and probe testbenches
    # include the same regenerated gen.cpp.
    for top in TOPS:
        todo = [n for n in names if BENCHES[n][1] == top]
        if not todo:
            continue
        workdir = Path(tempfile.mkdtemp(prefix=f"fir2pyc_cachetb_{top}_"))

        def log(msg: str, _w=workdir) -> None:
            print(msg, flush=True)
            with open(_w / "log.txt", "a") as fh:
                fh.write(msg + "\n")

        try:
            print(f"== building {top} with the current fir2pyc", flush=True)
            if not build_model(top, workdir, log):
                for name in todo:
                    print(f"   {name}: BUILD-ERROR (model) -- nothing was checked",
                          flush=True)
                    bump("BUILD-ERROR")
                continue
            for name in todo:
                runs: list = a.seeds if name == "probe" else [None]
                exe = compile_tb(name, workdir, log)
                if exe is None:
                    for seed in runs:
                        bump("BUILD-ERROR")
                        print(f"   {name} seed={seed}: BUILD-ERROR", flush=True)
                    continue
                for seed in runs:
                    verdict, _last = run_exe(name, exe, seed, workdir, log)
                    bump(verdict)
                    print(f"   {name} seed={seed}: {verdict}", flush=True)
            if a.keep:
                print(f"   kept: {workdir}", flush=True)
        finally:
            if not a.keep:
                shutil.rmtree(workdir, ignore_errors=True)

    print("\n=== summary ===")
    for v in ("PASS", "FAIL", "BUILD-ERROR", "CRASH"):
        if counts.get(v):
            print(f"  {v:12s} {counts[v]}")
    bad = counts.get("FAIL", 0)
    unchecked = counts.get("BUILD-ERROR", 0) + counts.get("CRASH", 0)
    if unchecked:
        print(f"  ({unchecked} run(s) verified NOTHING: build error or crash)")
    return 1 if (bad or unchecked) else 0


if __name__ == "__main__":
    sys.exit(main())
