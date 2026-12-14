"""Cycle-accurate equivalence checker: evalfir golden vs pycc C++ model.

Flow (the `check` subcommand): parse the .fir once -> lower to pyc MLIR with
the pristine AST (evalfir patches bare widths on shared FirType objects, so
the lowering must run first) -> pycc --emit=cpp -> generate a C++ driver that
replays the same random stimulus into the generated model -> compare every
output leaf of every cycle against the evalfir golden evaluator.

Cycle convention (both sides): outputs of cycle i are sampled after driving
cycle-i inputs and the combinational settle, BEFORE the clock edge (evalfir
`cycle()` returns pre-edge outputs; the driver samples after eval() and then
runs the low step and the posedge: eval, tick_sample, tick_commit, and a
final eval() so reads see what the edge committed).

The model interface is pycc's current one -- `eval()`, `tick_sample()`,
`tick_commit()` (`comb`/`tick`/`commit` were removed upstream in 5e3848f).
Edge detection remembers the previous clock LEVEL and is updated by every
`tick_sample()` call, so each level of the cycle needs its own call: the low
step records the falling edge, without which the next rise is not detected.

Reset: cycle 0 is a reset cycle.  The golden evaluator runs `reset_cycle`
(regreset regs take init); the driver asserts the module reset port (a
stimulus column) for that edge.  The trailing pyc_rst arg stays a tie-off
(0) in the driver, exactly as in production flows (v2p testbenches drive
.pyc_rst(1'b0)): bare FIRRTL regs have no reset, so on both sides they
latch their D tree on every edge including the reset one, matching the
lowering's `bare reg = %pyc_rst tie-off + init 0` emission.  Comparison
still starts at cycle 1 for modules with regreset regs and at cycle 0 for
plain-reg-only designs.

Wide leaves (>64 bits) cross the C++/Python boundary word-by-word: stimulus
values and printed outputs carry one decimal word per 64 bits, low word
first.  Clockless modules (no clock input port) are pure combinational: a
single stimulus line is driven, comb settles once, outputs are compared at
cycle 0 against one golden evaluation (--cycles is forced to 1).
"""

from __future__ import annotations

import os
import random
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from pathlib import Path


def _default_pycc() -> str:
    """Locate pycc without hard-coding one user's home directory.

    Order: $PYCC, then $PYCIRCUIT_ROOT/.pycircuit_out/toolchain/install/bin/pycc
    (the standard in-tree toolchain), then whatever `pycc` is on $PATH.  A
    hard-coded absolute path silently picks up another checkout's build, and
    pycc builds differ in behaviour (an older/newer build fails passes the
    other one passes).
    """
    env = os.environ.get("PYCC")
    if env:
        return env
    root = os.environ.get("PYCIRCUIT_ROOT")
    if root:
        cand = Path(root) / ".pycircuit_out/toolchain/install/bin/pycc"
        if cand.exists():
            return str(cand)
    return shutil.which("pycc") or "pycc"


DEFAULT_PYCC = _default_pycc()


def _run_killing_group(cmd, timeout, **kw):
    """subprocess.run that reaps the WHOLE process tree on timeout.

    `c++` is only a driver: the work is done by a child `cc1plus`, and pycc
    may fork too.  subprocess.run kills just the process it started, so on a
    timeout those children survive as orphans holding ~1.6 GB each.  On the
    2026-12-11 BOOM memory sweep four timed-out reference builds left their
    cc1plus running; one of them outlived the sweep by 20 minutes.  Start the
    child in its own process group and signal the group instead.
    """
    kw.pop("start_new_session", None)
    # subprocess.run's conveniences, spelled for Popen.
    if kw.pop("capture_output", False):
        kw.setdefault("stdout", subprocess.PIPE)
        kw.setdefault("stderr", subprocess.PIPE)
    if kw.pop("text", False):
        kw["universal_newlines"] = True
    proc = subprocess.Popen(cmd, start_new_session=True, **kw)
    try:
        out, err = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        # proc is the group leader, so its pid IS the pgid.  Signal the group
        # even if the leader itself has exited: that is what reaches the
        # children it left behind.
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.kill()
        proc.communicate()
        raise
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def _cxx_accepts(compiler: str, flag: str) -> bool:
    """Does `compiler` take `flag`?  clang has no -fno-ipa-sra and fails on
    it, so the GCC workaround must not be passed to it blindly."""
    try:
        p = subprocess.run([compiler, flag, "-x", "c++", "-fsyntax-only",
                            os.devnull], capture_output=True, text=True,
                           timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return p.returncode == 0


_IPA_SRA_FLAG: dict[str, str] = {}


def _no_ipa_sra_flag(compiler: str) -> str:
    """'-fno-ipa-sra' where the compiler has it (GCC), '' elsewhere (clang).

    GCC 11 miscompiles the runtime library's variadic `concat`
    (pyc_bits.hpp, the 3+-operand overload) at -O2.  A bank of 512 one-bit
    registers is rebuilt every cycle with one `concat(a0, ..., a511)`; with
    ipa-sra on, GCC reports 248 of those operands as "used uninitialized" and
    compiles their bits to 0, so the model reads back zeros where a 1 was
    written.  The same source is right at -O1, at -O0, with ipa-sra off and
    under clang -O2, and the library initializes every word: the optimizer is
    at fault, not the code.  Reproducer: the `probe.cpp` written by
    tests/test_async_mem_nm.py::TestRunnerCompiler (70 lines, library only).
    Symptom it caused: `check --vs reg-bank` reported the BOOM TageTable
    modules as mismatches (24 to 133 mismatching cycle/ports out of 400
    cycles x 12 output leaves) although both lowerings were right.  Both
    models of a check are always built with the same flags.
    """
    if compiler not in _IPA_SRA_FLAG:
        _IPA_SRA_FLAG[compiler] = ("-fno-ipa-sra"
                                   if _cxx_accepts(compiler, "-fno-ipa-sra")
                                   else "")
    return _IPA_SRA_FLAG[compiler]


def _build_timeout() -> int:
    """Seconds a model build (pycc, compile, run) may take before the check
    gives up as `inconclusive`.  $FIR2PYC_BUILD_TIMEOUT overrides the 300 s
    default; a value that is not a positive integer is refused rather than
    silently ignored, because a typo would then read as a timeout."""
    raw = os.environ.get("FIR2PYC_BUILD_TIMEOUT")
    if raw is None or not raw.strip():
        return 300
    try:
        value = int(raw)
    except ValueError:
        raise SystemExit(f"FIR2PYC_BUILD_TIMEOUT must be an integer number of "
                         f"seconds, got {raw!r}") from None
    if value <= 0:
        raise SystemExit(f"FIR2PYC_BUILD_TIMEOUT must be positive, got {value}")
    return value


def _runner_compile_command(include: str, workdir: str, driver: str,
                            runner: str) -> list[str]:
    """Command that builds a runner from the pycc-generated model.

    The flags are fixed on purpose: both models of a `--vs reg-bank` check
    must be built the same way, or a difference between them could be the
    compiler rather than the design.  Override with $FIR2PYC_CXXFLAGS only
    to isolate a compiler problem (space separated, they replace the
    defaults; $FIR2PYC_CXX picks the compiler, default `c++`).
    """
    compiler = os.environ.get("FIR2PYC_CXX", "c++")
    flags = os.environ.get("FIR2PYC_CXXFLAGS")
    if flags is not None:
        cxxflags = flags.split()
    else:
        # -O2: the level every published fir2pyc number was taken at.
        # -ftemplate-depth: the wide concat recurses once per operand, past
        # g++'s default of 900; the limit caps instantiation only.
        cxxflags = ["-O2", _no_ipa_sra_flag(compiler), "-std=c++20",
                    "-ftemplate-depth=65536"]
        cxxflags = [f for f in cxxflags if f]
    return [compiler, *cxxflags, "-I", include, "-I", workdir, driver,
            "-o", runner]


DRIVER_TEMPLATE = r"""// eqcheck C++ driver (generated by fir2pyc check) -- do not edit.
// Replays stimulus lines into the pycc-generated model and prints one
// "ST <cycle> <out...>" line per cycle, sampled pre-edge (comb settled).
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include "gen.cpp"

using Dut = pyc::gen::%%CLASS%%;

int main(int argc, char** argv) {
  if (argc < 3) {
    std::cerr << "usage: runner <stim.txt> <ncycles>\n";
    return 2;
  }
  std::ifstream in(argv[1]);
  if (!in) { std::cerr << "cannot open stim file\n"; return 2; }
  const long n = std::stol(argv[2]);
  Dut dut;
  for (long c = 0; c < n; ++c) {
    std::uint64_t x;
    std::vector<std::uint64_t> vals;
    for (unsigned i = 0; i < %%NIN%%; ++i) {
      if (!(in >> x)) { std::cerr << "stim short at cycle " << c << "\n"; return 2; }
      vals.push_back(x);
    }
%%DRIVES%%
    // pyc_rst is a tie-off arg (always 0; the v2p convention this flow
    // lowers bare regs against -- see lower.py module docstring).  The
    // module's own reset port (a stimulus column) handles regreset regs.
    dut.pyc_rst = pyc::cpp::Bits<1>{ 0x0ull };
    dut.eval();  // settle combinational outputs from current state + inputs
    std::cout << "ST " << c%%PRINTS%% << "\n";
    // Edge protocol of the current model interface (eval / tick_sample /
    // tick_commit replaced comb / tick / commit).  Edge detection keeps the
    // previous clock LEVEL, so every level needs its own sample: the low
    // step registers the falling edge, the high step the rising one.
    dut.%%CLK%% = pyc::cpp::Bits<1>{0};
    dut.eval(); dut.tick_sample(); dut.tick_commit();
    dut.%%CLK%% = pyc::cpp::Bits<1>{1};
    dut.eval(); dut.tick_sample(); dut.tick_commit();
    dut.eval();  // publish what the rising edge committed
  }
  return 0;
}
"""


COMB_DRIVER_TEMPLATE = r"""// eqcheck C++ combinational driver (generated by fir2pyc check) -- do not edit.
// Clockless module: drives one stimulus line, settles comb once, and prints
// one "ST 0 <out...>" line (one decimal word per 64 bits, low word first).
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>
#include "gen.cpp"

using Dut = pyc::gen::%%CLASS%%;

int main(int argc, char** argv) {
  if (argc < 2) {
    std::cerr << "usage: runner <stim.txt>\n";
    return 2;
  }
  std::ifstream in(argv[1]);
  if (!in) { std::cerr << "cannot open stim file\n"; return 2; }
  std::uint64_t x;
  std::vector<std::uint64_t> vals;
  for (unsigned i = 0; i < %%NIN%%; ++i) {
    if (!(in >> x)) { std::cerr << "stim short\n"; return 2; }
    vals.push_back(x);
  }
  Dut dut;
%%DRIVES%%
  dut.eval();  // settle combinational outputs from inputs (no state)
  std::cout << "ST 0"%%PRINTS%% << "\n";
  return 0;
}
"""


def _mlir_name(key) -> str:
    """Port leaf (name, path) -> fir2pyc MLIR arg/result name, replicating
    lower.py ModuleLower._arg_name so eqcheck names match the emitted
    arg_names/result_names verbatim (non-identifier bundle fields get the
    `f`-prefix via lower.sanitize_seg, e.g. numeric field `3` -> `f3`,
    which also decides the pycc gen.cpp Wire member name)."""
    from .lower import _name_join, _path_segments, sanitize_seg
    root, path = key
    segs = []
    for seg in _path_segments(path):
        if seg.startswith("."):
            raw = seg[1:]
            segs.append(raw if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", raw)
                        else sanitize_seg(raw, {}))
        else:
            segs.append(seg)
    name = root + ".".join(_name_join(segs))
    name = re.sub(r"[^A-Za-z0-9_.\[\]]", "_", name)
    # canonical port path: a segment must follow ']' with a dot
    return re.sub(r"\](?=[A-Za-z_])", "].", name)


def _member(name: str) -> str:
    """pycc C++ Wire member name for an MLIR arg/result name."""
    return re.sub(r"[^A-Za-z0-9_]", "_", name)


def _note(kind, detail):
    print(f"[{kind}] {detail}", file=sys.stderr)


def _collect_interface(mod):
    """Ordered port leaves: (key, width, kind) for inputs, (key, width) for
    outputs, mirroring ModuleLower's port iteration order.  Takes the Module
    (not an evaluator) so memory modules, which the golden evaluator refuses,
    have the same port walk as every other module."""
    in_leaves, out_leaves = [], []
    for p in mod.ports:
        for path, t, flipped in p.type.leaves():
            if t.kind in ("uint", "sint") and t.width <= 0:
                continue
            is_in = (p.direction == "input") != flipped
            if is_in:
                in_leaves.append(((p.name, path), t.width, t.kind))
            elif t.kind not in ("clock", "reset", "asyncreset"):
                out_leaves.append(((p.name, path), t.width))
    return in_leaves, out_leaves


def _gen_stimulus(in_leaves, cycles, seed, inputs_filter=None):
    """Per-cycle input dicts; cycle 0 asserts every reset-kind port, clock
    ports are pinned to 0 (the driver toggles the clock wire itself).
    `inputs_filter` (list of substrings, or None): random stimulus is only
    kept for input leaves whose MLIR name matches one of the substrings;
    non-matching data leaves are tied to 0 (large-IO modules).  Both the
    golden evaluator and the C++ model see the identical reduced values."""
    rng = random.Random(seed)

    def one(reset):
        ins = {}
        for key, w, kind in in_leaves:
            if kind == "clock":
                ins[key] = 0
            elif kind in ("reset", "asyncreset"):
                ins[key] = 1 if reset else 0
            else:
                v = rng.getrandbits(w)
                if inputs_filter and not any(
                        s in _mlir_name(key) for s in inputs_filter):
                    v = 0
                ins[key] = v
        return ins
    return [one(i == 0) for i in range(cycles)]


def _kwords(width: int) -> int:
    """64-bit words needed to carry a leaf of `width` bits."""
    return (width + 63) // 64


def _leaf_width(in_leaves, key):
    for k, w, _k in in_leaves:
        if k == key:
            return w
    return 1


def _run_model(args, workdir, mlir_text, in_leaves, out_leaves, clockless,
               stim, cycles):
    """pycc the MLIR, generate the driver, replay `stim`, return the outputs.

    Returns (rows, in_members, out_members):
      rows         cycle -> list of output words (low 64-bit word first)
      in_members   [(member, key, width)] in stimulus column order
      out_members  [(member, key, width)] in output word order
    or an int exit code (always 2) when any step fails.

    The driver samples outputs pre-edge after the combinational settle, which
    is the convention the evalfir golden also uses, so a trace produced here is
    directly comparable with one produced by the golden evaluator.
    """
    pycc = Path(os.environ.get("PYCC", DEFAULT_PYCC))
    include = pycc.resolve().parents[1] / "include"
    mlir_path = workdir / "model.mlir"
    mlir_path.write_text(mlir_text)
    gen_cpp = workdir / "gen.cpp"
    try:
        proc = _run_killing_group([str(pycc), str(mlir_path), "--emit=cpp",
                                   "--logic-depth",
                                   str(int(getattr(args, "logic_depth", 1024))),
                                   "-o", str(gen_cpp)], 900,
                                  capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        print("pycc timed out (900s)", file=sys.stderr)
        return 2
    if proc.returncode != 0:
        print(f"pycc failed (exit {proc.returncode}); stderr tail:",
              file=sys.stderr)
        print("\n".join(proc.stderr.splitlines()[-30:]), file=sys.stderr)
        return 2

    gen_cpp_text = gen_cpp.read_text()
    members = set(re.findall(r"pyc::cpp::Wire<\d+> (\w+)\{\};",
                             gen_cpp_text))
    # pycc mints C++ member names with NameTable::unique(), which pre-reserves
    # its own method names ({"tick", "tick_compute", "eval", "reset",
    # "pyc_register_probes"}): a FIRRTL port called `reset` becomes `reset_2`
    # in gen.cpp.  Every port is followed by a trace_port(member, "<canonical
    # port name>") line, which is the authoritative port -> member map, so use
    # it instead of guessing the rename.
    # trace_port(<member>, "<canonical port name>") -> map canonical -> member
    trace_map = {canon: mem for mem, canon in re.findall(
        r'trace_port\((\w+),\s*"([^"]*)"\);', gen_cpp_text)}
    m = re.search(r"func\.func @(\w+)\(", mlir_text)
    if not m:
        print("no func.func in emitted MLIR", file=sys.stderr)
        return 2
    symbol = m.group(1)

    # Resolve a port leaf to its C++ member: trace_port map first (handles
    # pycc's reserved-name rename), else the plain sanitized name.
    def _port_member(key) -> str:
        canon = _mlir_name(key)
        mem = _member(canon)
        return trace_map.get(canon, trace_map.get(mem, mem))

    # C++ wire members for every driven input / read output; verify by name.
    in_members = []   # (stim column index preserved via in_leaves order)
    clk_member = None
    for key, _w, kind in in_leaves:
        mem = _port_member(key)
        if mem not in members:
            print(f"member {mem} (from port {_mlir_name(key)}) not found in "
                  f"generated model; members={sorted(members)[:20]}...",
                  file=sys.stderr)
            return 2
        if kind == "clock" and clk_member is None:
            clk_member = mem
        if kind != "clock":
            in_members.append((mem, key, _leaf_width(in_leaves, key)))
    if clk_member is None and not clockless:
        print("clock port member not found in generated model",
              file=sys.stderr)
        return 2
    out_members = []
    for key, w in out_leaves:
        mem = _port_member(key)
        if mem not in members:
            print(f"result member {mem} (from {_mlir_name(key)}) not found "
                  f"in generated model", file=sys.stderr)
            return 2
        out_members.append((mem, key, w))

    # ---- stim file ------------------------------------------------------
    # Values >64 bits cross as one decimal word per 64 bits, low word first;
    # the stim column count and NIN below are in words, not leaves.
    stim_path = workdir / "stim.txt"
    with open(stim_path, "w") as f:
        for ins in stim:
            toks = []
            for _mem, key, w in in_members:
                v = ins.get(key, 0)
                for i in range(_kwords(w)):
                    toks.append(str((v >> (64 * i)) & 0xFFFFFFFFFFFFFFFF))
            f.write(" ".join(toks) + "\n")

    # ---- driver ---------------------------------------------------------
    drives, off = [], 0
    for mem, _k, w in in_members:
        kw = _kwords(w)
        words = ", ".join(f"vals[{off + i}]" for i in range(kw))
        drives.append(f"    dut.{mem} = pyc::cpp::Bits<{w}>{{{words}}};")
        off += kw
    prints = []
    for mem, _k, w in out_members:
        if _kwords(w) == 1:
            prints.append(f" << \" \" << dut.{mem}.value()")
        else:
            for i in range(_kwords(w)):
                prints.append(f" << \" \" << dut.{mem}.word({i})")
    tmpl = COMB_DRIVER_TEMPLATE if clockless else DRIVER_TEMPLATE
    driver = (tmpl
              .replace("%%CLASS%%", symbol)
              .replace("%%NIN%%", str(off))
              .replace("%%DRIVES%%", "\n".join(drives))
              .replace("%%CLK%%", clk_member or "pyc_clk")
              .replace("%%PRINTS%%", "".join(prints)))
    driver_path = workdir / "driver.cpp"
    driver_path.write_text(driver)

    runner = workdir / "runner"
    # A module with many registers (a large memory lowered to a register
    # bank reaches thousands) makes pycc emit one wide concatenation whose
    # template argument list recurses once per leaf, past g++'s default limit
    # of 900.  The limit only caps how deep g++ will instantiate; raising it
    # changes no semantics.
    #
    # Such a reference (Rob, BIMBranchPredictorBank: ~8000 registers) can also
    # fail to compile within the limit.  That is an inconclusive run, NOT a
    # mismatch: report it as exit 5.  Letting TimeoutExpired escape would exit
    # 1, which every sweep reads as MISMATCH.
    #
    # The limit is 300 s unless $FIR2PYC_BUILD_TIMEOUT (seconds) raises it.
    # Raising it is the only way to reach a verdict on those references: they
    # time out at 300 s on an idle machine too, so a quieter machine does not
    # help.  Keep the two uses of the limit the same value or the reference
    # and the candidate are held to different standards.
    build_timeout = _build_timeout()
    try:
        comp = _run_killing_group(
            _runner_compile_command(str(include), str(workdir),
                                    str(driver_path), str(runner)),
            build_timeout, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        print(f"runner compile timed out ({build_timeout}s): inconclusive, "
              "this model was never run (raise $FIR2PYC_BUILD_TIMEOUT to "
              "give it longer)", file=sys.stderr)
        return 5
    if comp.returncode != 0:
        print(f"runner compile failed; stderr tail:", file=sys.stderr)
        print("\n".join(comp.stderr.splitlines()[-30:]), file=sys.stderr)
        return 2
    try:
        runp = _run_killing_group([str(runner), str(stim_path), str(cycles)],
                                  build_timeout, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        print(f"runner timed out ({build_timeout}s): inconclusive",
              file=sys.stderr)
        return 5
    if runp.returncode != 0:
        print(f"runner failed (exit {runp.returncode}): {runp.stderr[:500]}",
              file=sys.stderr)
        return 2
    rows = {}
    for line in runp.stdout.splitlines():
        if line.startswith("ST "):
            parts = line.split()
            rows[int(parts[1])] = [int(x) for x in parts[2:]]
    return rows, in_members, out_members


def _words_to_leaves(out_members, words):
    """Flat output words -> {port key: value}, one entry per output leaf."""
    m64 = (1 << 64) - 1
    out, col = {}, 0
    for _mem, key, w in out_members:
        kw = _kwords(w)
        v = 0
        for i, x in enumerate(words[col:col + kw]):
            v |= (x & m64) << (64 * i)
        col += kw
        out[key] = v & ((1 << w) - 1)
    return out


def _run_regbank(args, mod, mlir_ref, mlir_cand, workdir):
    """check --vs reg-bank: compare two lowerings of one memory module.

    Reference = every memory as a bank of registers, candidate = every memory
    as pyc.async_mem_nm.  Both are C++ models driven by the SAME driver source
    and the SAME stimulus file, so port mapping, sampling point and cycle
    protocol cannot differ between them.  Outputs are aligned by port key.
    """
    module, cycles, seed = args.module, args.cycles, args.seed
    if getattr(args, "golden_only", False):
        print("--golden-only applies to the default --vs evalfir; there is "
              "no evalfir trace in reg-bank mode", file=sys.stderr)
        return 2
    in_leaves, out_leaves = _collect_interface(mod)
    clockless = all(kind != "clock" for _k, _w, kind in in_leaves)
    if clockless and cycles != 1:
        _note("note", "module has no clock port: combinational mode "
              "(one drive -> comb -> sample), forcing cycles=1")
        cycles = 1
    inputs_filter = [s.strip()
                     for s in (getattr(args, "inputs", "") or "").split(",")
                     if s.strip()] or None
    if inputs_filter:
        print(f"input filter: {inputs_filter} (non-matching input leaves "
              f"driven 0)")
    stim = _gen_stimulus(in_leaves, cycles, seed, inputs_filter)

    # Both lowerings must expose the same ports.  They come from the same
    # module, so a difference here is a fir2pyc bug, not something to paper
    # over by comparing columns by position.
    (workdir / "ref").mkdir(parents=True, exist_ok=True)
    (workdir / "cand").mkdir(parents=True, exist_ok=True)
    ref = _run_model(args, workdir / "ref", mlir_ref, in_leaves, out_leaves,
                     clockless, stim, cycles)
    if isinstance(ref, int):
        print("  (while building the register-bank reference)", file=sys.stderr)
        return ref
    cand = _run_model(args, workdir / "cand", mlir_cand, in_leaves,
                      out_leaves, clockless, stim, cycles)
    if isinstance(cand, int):
        print("  (while building the async_mem_nm candidate)", file=sys.stderr)
        return cand
    rows_ref, in_ref, out_ref = ref
    rows_cand, in_cand, out_cand = cand
    if in_ref != in_cand or out_ref != out_cand:
        print("the two lowerings map ports to different C++ members; the "
              "driver would not be driving the same signals",
              file=sys.stderr)
        return 2

    # ---- compare, aligned by port key ------------------------------------
    total_words = sum(_kwords(w) for _k, w in out_leaves)
    if out_leaves and rows_ref and len(next(iter(rows_ref.values()))) != total_words:
        print(f"runner printed {len(next(iter(rows_ref.values())))} output "
              f"words, expected {total_words}", file=sys.stderr)
        return 2
    max_print = max(0, int(getattr(args, "max_print", 5)))
    n_cmp = min(cycles, len(rows_ref), len(rows_cand))
    fails = 0
    for c in range(n_cmp):
        a = _words_to_leaves(out_ref, rows_ref[c])
        b = _words_to_leaves(out_cand, rows_cand[c])
        for key, w in out_leaves:
            if a.get(key, 0) != b.get(key, 0):
                fails += 1
                if fails <= max_print:
                    print(f"MISMATCH cycle {c} port {_mlir_name(key)}: "
                          f"reg-bank={a.get(key, 0)} (0x{a.get(key, 0):x}) "
                          f"async_mem_nm={b.get(key, 0)} "
                          f"(0x{b.get(key, 0):x})")
    if fails:
        print(f"FAIL {module}: {fails} mismatching cycle/ports over "
              f"{n_cmp} compared cycles (0..{n_cmp - 1})")
        return 1
    n_mem = sum(1 for ln in mlir_cand.splitlines() if "pyc.async_mem_nm" in ln)
    n_bank = sum(1 for ln in mlir_ref.splitlines() if "pyc.async_mem_nm" in ln)
    mode = ", combinational" if clockless else ""
    print(f"PASS {module}: MATCH over {n_cmp} compared cycles "
          f"(cycle 0..{n_cmp - 1}, {len(out_leaves)} output leaves{mode}, "
          f"seed={seed}); memories: reference async_mem_nm={n_bank}, "
          f"candidate async_mem_nm={n_mem}")
    return 0


def run(args) -> int:
    from .cli import run_with_big_stack
    from .fir_parser import parse_fir_file
    from .lower import lower_circuit

    module, cycles, seed = args.module, args.cycles, args.seed
    vs = getattr(args, "vs", "evalfir")
    workdir = Path(args.workdir) if args.workdir else Path(
        tempfile.mkdtemp(prefix="fir2pyc_check_"))
    workdir.mkdir(parents=True, exist_ok=True)
    print(f"check {module}: cycles={cycles} seed={seed} workdir={workdir}"
          + (f" vs={vs}" if vs != "evalfir" else ""))

    # ---- parse + lower (big stack) + golden evaluator ------------------
    class _NotFound(Exception):
        pass

    def _work():
        circuit = parse_fir_file(args.fir)
        if module not in circuit.modules:
            raise _NotFound(module)
        mod = circuit.modules[module]
        if vs == "reg-bank":
            from .fir_parser import Inst, MemDecl, MemPort, When

            def _scan(stmts, depth=0):
                """(has_mem, has_inst) over the body, When blocks included."""
                has_mem = has_inst = False
                for st in stmts:
                    if isinstance(st, (MemDecl, MemPort)):
                        has_mem = True
                    elif isinstance(st, Inst):
                        has_inst = True
                    elif isinstance(st, When) and depth < 500:
                        a, b = _scan(st.then, depth + 1)
                        has_mem |= a
                        has_inst |= b
                        if st.els:
                            a, b = _scan(st.els, depth + 1)
                            has_mem |= a
                            has_inst |= b
                return has_mem, has_inst

            has_mem, has_inst = _scan(mod.body)
            # Reference: every memory below the cap, so all of them become a
            # bank of pyc.reg (lower._collect_mem: depth > cap -> async_mem_nm).
            # Candidate: cap 0, so every memory becomes pyc.async_mem_nm.
            mlir_ref = lower_circuit(circuit, module, note=_note,
                                     mem_reg_bank_cap=1 << 62)
            mlir_cand = lower_circuit(circuit, module, note=_note,
                                      mem_reg_bank_cap=0)
            return mod, (has_mem, has_inst), (mlir_ref, mlir_cand)
        # Lower FIRST: evalfir patches decl widths in place on shared types.
        mlir = lower_circuit(circuit, module, note=_note)
        from .evalfir import ModuleEval
        return circuit, circuit.modules[module], (mlir, ModuleEval(circuit,
                                                                   circuit.modules[module]))

    try:
        _parsed = run_with_big_stack(_work)
    except _NotFound:
        print(f"module {module!r} not found", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001 - report golden-side failures
        print(f"golden setup failed: {type(exc).__name__}: {exc}",
              file=sys.stderr)
        return 3

    if vs == "reg-bank":
        _mod, _flags, _mlirs = _parsed
        has_mem, has_inst = _flags
        _mlir_ref, _mlir_cand = _mlirs
        if has_inst:
            print(f"reg-bank check needs a module without sub-instances "
                  f"(no Inst); {module} has them", file=sys.stderr)
            return 2
        if not has_mem:
            print(f"reg-bank check needs a module with a memory; {module} "
                  f"has none, so both lowerings would be identical. Use the "
                  f"default --vs evalfir.", file=sys.stderr)
            return 2
        return _run_regbank(args, _mod, _mlir_ref, _mlir_cand, workdir)

    circuit, mod, (_mlir_text, me) = _parsed

    in_leaves, out_leaves = _collect_interface(mod)
    clockless = all(kind != "clock" for _k, _w, kind in in_leaves)
    if clockless and cycles != 1:
        _note("note", "module has no clock port: combinational mode "
              "(one drive -> comb -> sample), forcing cycles=1")
        cycles = 1
    inputs_filter = [s.strip()
                     for s in (getattr(args, "inputs", "") or "").split(",")
                     if s.strip()] or None
    if inputs_filter:
        print(f"input filter: {inputs_filter} (non-matching input leaves "
              f"driven 0)")
    stim = _gen_stimulus(in_leaves, cycles, seed, inputs_filter)

    # ---- golden run ----------------------------------------------------
    trace = []
    try:
        for i, ins in enumerate(stim):
            outs = me.reset_cycle(ins) if i == 0 else me.cycle(ins)
            trace.append(outs)
    except Exception as exc:  # noqa: BLE001
        print(f"golden eval failed at cycle {len(trace)}: "
              f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 3

    trace_path = workdir / "golden_trace.txt"
    with open(trace_path, "w") as f:
        f.write(f"# fir2pyc golden trace module={module} cycles={cycles} "
                f"seed={seed}\n")
        for i, (ins, outs) in enumerate(zip(stim, trace)):
            f.write(f"cycle {i}\n")
            for key, _w, _k in in_leaves:
                f.write(f"  in  {_mlir_name(key)} = {ins.get(key)}\n")
            for key, _w in out_leaves:
                f.write(f"  out {_mlir_name(key)} = {outs.get(key, 0)}\n")

    has_regreset = any(m[2] for m in me.reg_meta.values())
    start = 1 if has_regreset else 0
    print(f"golden: {cycles} cycles -> {trace_path} (compare from cycle {start})")

    if args.golden_only:
        for i, outs in enumerate(trace):
            vals = " ".join(f"{_mlir_name(k)}={outs.get(k, 0)}"
                            for k, _w in out_leaves)
            print(f"cyc{i:3d} {vals}")
        print(f"PASS golden-only ({cycles} cycles, trace at {trace_path})")
        return 0

    # ---- pycc C++ model + driver ---------------------------------------
    built = _run_model(args, workdir, _mlir_text, in_leaves, out_leaves,
                       clockless, stim, cycles)
    if isinstance(built, int):
        return built
    rows, _in_members, _out_members = built

    # ---- compare ---------------------------------------------------------
    # Each printed output leaf is _kwords(w) decimal words, low word first.
    total_words = sum(_kwords(w) for _k, w in out_leaves)
    if out_leaves and rows and len(rows[0]) != total_words:
        print(f"runner printed {len(rows[0])} output words, expected "
              f"{total_words}", file=sys.stderr)
        return 2
    max_print = max(0, int(getattr(args, "max_print", 5)))
    m64 = (1 << 64) - 1
    n_cmp = min(cycles, len(rows))
    fails = 0
    for c in range(start, n_cmp):
        col = 0
        for key, w in out_leaves:
            kw = _kwords(w)
            mask = (1 << w) - 1
            g = trace[c].get(key, 0) & mask
            r = 0
            for i, x in enumerate(rows[c][col:col + kw]):
                r |= (x & m64) << (64 * i)
            col += kw
            r &= mask
            if g != r:
                fails += 1
                if fails <= max_print:
                    msg = (f"MISMATCH cycle {c} port {_mlir_name(key)}: "
                           f"golden={g} (0x{g:x}) cpp={r} (0x{r:x})")
                    if kw > 1:
                        bad = [i for i in range(kw)
                               if (g >> (64 * i)) & m64 != (r >> (64 * i)) & m64]
                        msg += f" (differing words: {bad})"
                    print(msg)
    if fails:
        print(f"FAIL {module}: {fails} mismatching cycle/ports over "
              f"{n_cmp - start} compared cycles ({start}..{n_cmp - 1})")
        return 1
    mode = ", combinational" if clockless else ""
    print(f"PASS {module}: MATCH over {n_cmp - start} compared cycles "
          f"(cycle {start}..{n_cmp - 1}, {len(out_leaves)} output leaves"
          f"{mode}, seed={seed})")
    return 0
