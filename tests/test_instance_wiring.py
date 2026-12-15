"""Instance/port wiring regressions for the FIRRTL lowerer.

Both cases below used to lower *silently* to constant 0 instead of the real
driver, which is the worst failure mode for a hardware importer: the model
still compiles and simulates, it just does not do what the RTL says.  Rocket's
TestHarness hit exactly these shapes, and the resulting model could never boot
(BootROM/AXI4 responses tied to 0).

Run with:  PYTHONPATH=src python -m pytest tests -q
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"


def emit(tmp_path: Path, fir_text: str, extra: tuple[str, ...] = ()) -> str:
    fir = tmp_path / "dut.fir"
    fir.write_text(fir_text)
    out = tmp_path / "dut.mlir"
    env = {**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"}
    subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out),
         *extra],
        check=True, capture_output=True, text=True, env=env,
    )
    return out.read_text()


def func_body(mlir: str, name: str) -> str:
    m = re.search(rf"^  func\.func @{name}\(.*?^  \}}$", mlir,
                  re.S | re.M)
    assert m, f"function @{name} not found"
    return m.group(0)


def instance_results(body: str) -> set[str]:
    out: set[str] = set()
    for m in re.finditer(r"^\s*(.+?)\s*=\s*pyc\.instance", body, re.M):
        for tok in m.group(1).split(","):
            tok = tok.strip()
            if tok.startswith("%"):
                out.add(tok)
    return out


def constants(body: str) -> set[str]:
    return {m.group(1) for m in
            re.finditer(r"^\s*(%\w+) = pyc\.constant", body, re.M)}


# ---------------------------------------------------------------------------
# 1. A two-instance connect cycle.
#
# FIRRTL 3.3 requires a declaration before its first use, so both `inst`
# statements precede the connects that close the cycle.  The cycle still
# cannot be expressed in SSA, so the lowerer must break exactly one edge with
# a wire; neither input may fall back to constant 0.
# ---------------------------------------------------------------------------

CYCLE_FIR = """\
FIRRTL version 3.3.0
circuit Top :
  module Mem :
    input clock : Clock
    input reset : UInt<1>
    input in : UInt<8>
    output out : UInt<8>
    out <= add(in, UInt<8>(1))

  module Ldut :
    input clock : Clock
    input reset : UInt<1>
    input in : UInt<8>
    output out : UInt<8>
    out <= add(in, UInt<8>(2))

  module Top :
    input clock : Clock
    input reset : UInt<1>
    output out : UInt<8>
    inst mem of Mem
    inst ldut of Ldut
    mem.in <= ldut.out
    ldut.in <= mem.out
    mem.clock <= clock
    mem.reset <= reset
    ldut.clock <= clock
    ldut.reset <= reset
    out <= mem.out
"""


def test_connect_before_inst_declaration(tmp_path):
    body = func_body(emit(tmp_path, CYCLE_FIR), "Top")

    # Both instances keep their single input.  The cycle cannot be expressed
    # in SSA, so exactly one edge is broken by a wire driven afterwards.
    insts = re.findall(r"= pyc\.instance .*callee = @(?:Mem|Ldut)", body)
    assert len(insts) == 2, body
    assert body.count("pyc.instance") == 2
    assert body.count("pyc.wire") >= 1
    assert body.count("pyc.assign") >= 1
    # Neither input may fall back to constant 0: each one carries the other
    # instance's result, directly or through the cycle wire.
    for name, src in (("mem", "Ldut"), ("ldut", "Mem")):
        line = next(ln for ln in body.splitlines()
                    if "pyc.instance" in ln and f'name = "{name}"' in ln)
        arg = instance_data_arg(line)
        assert fed_by_inst(body, arg, src), line
    # No instance may gain an extra result (the old bug turned `ldut.in` into
    # an output, giving @Ldut two results and no inputs).
    for name in ("Mem", "Ldut"):
        m = re.search(rf"= pyc\.instance [^\n]*callee = @{name}\b[^\n]*", body)
        assert m, f"{name} instance missing"
        assert " -> i8" in m.group(0).split(" : ")[-1], m.group(0)


# ---------------------------------------------------------------------------
# 2. Bulk connect through a flipped bundle member.
#
# `s.auto.in <- auto.slave_in` mixes directions: the request leaves flow into
# the instance, the response leaves (`ready`) flow back out to the host.  The
# reverse half used to be discarded for every Port/Inst-rooted RHS, leaving the
# host output undriven.
# ---------------------------------------------------------------------------

FLIPPED_FIR = """\
FIRRTL version 1.1.0
circuit Top :
  module Slave :
    input clock : Clock
    input reset : UInt<1>
    output auto : { flip in : { a : { flip ready : UInt<1>, valid : UInt<1> } } }
    auto is invalid
    auto.in.a.ready <= UInt<1>("h1")

  module Top :
    input clock : Clock
    input reset : UInt<1>
    output auto : { flip slave_in : { a : { flip ready : UInt<1>, valid : UInt<1> } } }
    inst s of Slave
    s.auto.in <- auto.slave_in
    s.clock <= clock
    s.reset <= reset
"""


def test_bulk_connect_flipped_member_reverse_direction(tmp_path):
    body = func_body(emit(tmp_path, FLIPPED_FIR), "Top")
    results = instance_results(body)
    consts = constants(body)
    m = re.search(r"^\s*return (.*?) :", body, re.M)
    assert m, body
    returned = [t.strip() for t in m.group(1).split(",")]

    # The host's `ready` output must come from the Slave instance, not 0.
    # Instance outputs are published through pre-created wires now, so follow
    # assign hops until reaching an instance result (or not).
    # assigns: dst -> src
    assigns = {m.group(1): m.group(2) for m in
               re.finditer(r"pyc\.assign (%[\w]+), (%[\w]+)", body)}

    def from_instance(tok: str, seen: frozenset = frozenset()) -> bool:
        if tok in results:
            return True
        if tok in assigns and tok not in seen:
            return from_instance(assigns[tok], seen | {tok})
        return False

    driven = [r for r in returned if from_instance(r)]
    assert driven, f"no output driven by an instance:\n{body}"
    assert not [r for r in returned if r in consts], (
        f"output tied to a constant:\n{body}")


# ---------------------------------------------------------------------------
# 3. Bulk connect rooted at a `wire`, with the mirrored bundle on the RHS.
#
# `w <- auto.in` transfers flipped members in the reverse direction, so
# `auto.in.*` (a module output) must be driven from the wire.  The lowerer used
# to skip those leaves outright, which left Rocket's BootROM output tied to 0
# behind a 513-entry ROM lookup that pycc then removed as dead code.
# ---------------------------------------------------------------------------

WIRE_BULK_FIR = """\
FIRRTL version 1.1.0
circuit Top :
  module Top :
    input clock : Clock
    input reset : UInt<1>
    output auto : { flip in : { d : { valid : UInt<1>, flip ready : UInt<1> } } }
    wire w : { d : { valid : UInt<1>, flip ready : UInt<1> } }
    w is invalid
    w <- auto.in
    w.d.ready <= UInt<1>("h1")
"""


def test_wire_bulk_connect_drives_module_output(tmp_path):
    body = func_body(emit(tmp_path, WIRE_BULK_FIR), "Top")
    consts = constants(body)
    m = re.search(r"^\s*return (.*?) :", body, re.M)
    assert m, body
    returned = [t.strip() for t in m.group(1).split(",")]
    assert not [r for r in returned if r in consts], (
        f"module output tied to a constant:\n{body}")


VECIDX_FIR = """
circuit T :
  module Pass :
    input clock : Clock
    input reset : UInt<1>
    input in : UInt<8>
    output out : UInt<8>
    out <= in
  module VecMod :
    input clock : Clock
    input reset : UInt<1>
    output out : UInt<8>[2]
    out[0] <= UInt<8>("h11")
    out[1] <= UInt<8>("h22")
  module T :
    input clock : Clock
    input reset : UInt<1>
    output dst : UInt<8>
    inst a of Pass
    inst v of VecMod
    a.in <= v.out[1]
    dst <= a.out
"""


def test_forward_reference_through_vector_index(tmp_path):
    """A vector-indexed forward reference must carry @VecMod's real result.

    Every vector-indexed source path used to miss its source leaf during
    wire-breaking, so the consuming input silently kept the constant-0
    default; Rocket's PTW `io.requestor[1]` bundle was dropped this way.
    """
    body = func_body(emit(tmp_path, VECIDX_FIR), "T")
    consumer = [ln for ln in body.splitlines()
                if "pyc.instance" in ln and 'name = "a"' in ln]
    assert consumer, body
    # v.out[1] must reach a.in, directly or through a wire -- never 0.
    assert fed_by_inst(body, instance_data_arg(consumer[0]), "VecMod"), body
    assert "pyc.constant 0 : i8" not in body, body


UNRESET_FIR = """\
FIRRTL version 3.3.0
circuit T :
  module T :
    input clock : Clock
    input reset : UInt<1>
    input d : UInt<8>
    output q : UInt<8>
    reg r : UInt<8>, clock with :
      reset => (UInt<1>(0), r)
    r <= d
    q <= r
"""


@pytest.mark.xfail(strict=True, reason=(
    "firtool 3.3 canonicalises 'reset => (const 0, self)' to a bare "
    "firrtl.reg, so the never-reset init is no longer visible to the "
    "dialect front end; the bare-register init-0 convention applies "
    "(docs/fir-dialect-frontend.md, known differences)"))
def test_never_reset_reg_tracks_next_during_reset(tmp_path):
    """`reset => (UInt<1>("h0"), x)` marks a register the RTL never resets.

    Approximating it with the primary reset freezes the register at a constant
    for the whole reset window.  Designs rely on those registers being seeded
    *during* reset -- Rocket's Frontend `s1_pc` is unreset on purpose so the
    fetch loop picks up `s2_pc` (the reset vector) before reset is released.
    Freezing it made s1_pc 0, which overwrote s2_pc with 0 on the first cycle
    after reset and left the core fetching from address 0.

    `init` must therefore be the register's own next value.
    """
    body = func_body(emit(tmp_path, UNRESET_FIR), "T")
    reg = [ln for ln in body.splitlines() if "pyc.reg" in ln]
    assert reg, body
    m = re.search(r"pyc\.reg (\S+), (\S+), (\S+), (\S+), (\S+)", reg[0])
    assert m, reg[0]
    d_operand, init_operand = m.group(4), m.group(5)
    # `d` is the wire driven from the input; init must be that same value, not
    # a constant 0.
    assert init_operand != "pyc::cpp::Bits<8>{}" and "constant 0" not in body, body
    assert init_operand == d_operand or init_operand.startswith("%"), (d_operand, init_operand)



# ---------------------------------------------------------------------------
# 6. An instance input whose driver *chain* (via nodes) references a
# LATER-declared instance's output.
#
# Rocket's Frontend: `fq.io.enq.valid <= or(icache.io.resp.valid, ...)` with
# `inst fq` declared before `inst icache`.  Instances emit in declaration
# order; folding fq's input operand evaluated icache.io.resp.valid while
# icache was unemitted, silently degrading it to constant 0 -- the fetch
# queue then never enqueued and the PC froze at the reset vector.
# ---------------------------------------------------------------------------

NODE_FWD_FIR = """\
FIRRTL version 1.1.0
circuit Top :
  module Prod :
    input clock : Clock
    input en : UInt<1>
    output io : { resp : { valid : UInt<1>, bits : { data : UInt<8> } } }
    io.resp.valid <= en
    io.resp.bits.data <= UInt<8>("h5a")

  module Cons :
    input clock : Clock
    input reset : UInt<1>
    input io : { enq : { flip ready : UInt<1>, valid : UInt<1>, bits : { pc : UInt<8> } } }
    output qout : UInt<8>
    io.enq.ready <= UInt<1>("h1")
    qout <= UInt<8>("h0")

  module Top :
    input clock : Clock
    input reset : UInt<1>
    input en : UInt<1>
    output out : UInt<8>
    inst c of Cons
    inst p of Prod
    c.clock <= clock
    c.reset <= reset
    p.clock <= clock
    p.en <= en
    node n1 = or(p.io.resp.valid, UInt<1>("h0"))
    c.io.enq.valid <= n1
    c.io.enq.bits.pc <= UInt<8>("h11")
    out <= mux(n1, p.io.resp.bits.data, UInt<8>("h0"))
"""


def test_node_chain_forward_reference_through_later_instance(tmp_path):
    body = func_body(emit(tmp_path, NODE_FWD_FIR), "Top")
    m = re.search(r"(%[\w]+) = pyc\.or (%[\w]+), (%[\w]+)", body)
    assert m, body
    lhs, a, b = m.groups()
    consts = constants(body)
    # The literal `UInt<1>("h0")` operand stays a constant; the slot holding
    # p.io.resp.valid must not.  So at most one operand is constant:
    assert (a in consts) + (b in consts) <= 1, (
        f"both or() operands constant -- instance output dropped:\n{body}")
    # The non-constant operand resolves to @Prod's result, directly or
    # through a wire.
    live = [x for x in (a, b) if x not in consts]
    assert any(fed_by_inst(body, x, "Prod") for x in live), body


def instance_results_of(body: str, callee: str) -> set:
    m = re.search(rf"^\s*(.+?)\s*=\s*pyc\.instance [^\n]*callee = @{callee}\b",
                  body, re.M)
    if not m:
        return set()
    return {t.strip() for t in m.group(1).split(",") if t.strip().startswith("%")}


# ---------------------------------------------------------------------------
# 7. ext outputs are deliberately not pre-wired: they are combinationally live
# on their inputs, so pre-wiring would close same-tick loops through the black
# box.  FIRRTL 3.3 requires the instance before its output is read, and the
# read must still bind directly to the ext result -- no constant stub and no
# forwarding wire.
# ---------------------------------------------------------------------------

EXT_FWD_FIR = """\
FIRRTL version 3.3.0
circuit T :
  extmodule Ext :
    input i : UInt<8>
    output o : UInt<8>

  module T :
    input clock : Clock
    input reset : UInt<1>
    input a : UInt<8>
    output q : UInt<8>
    inst e of Ext
    e.i <= a
    q <= e.o
"""


def test_ext_output_forward_reference_is_wired(tmp_path):
    fir = tmp_path / "dut.fir"
    fir.write_text(EXT_FWD_FIR)
    out = tmp_path / "dut.mlir"
    env = {**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"}
    r = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out)],
        capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    text = out.read_text()
    assert "pyc.ext_module @Ext" in text
    inst = next(l for l in text.splitlines() if "callee = @Ext" in l)
    res = inst.split("=", 1)[0].strip()
    assert f"return {res} : i8" in text
    # no constant stub and no forwarding wire for the ext output
    assert "pyc.constant" not in func_body(text, "T")
    assert "pyc.wire" not in func_body(text, "T")


def instance_data_arg(line: str) -> str:
    """Data input operand of an emitted `pyc.instance` line: the operands are
    (inputs..., parent clock, parent reset)."""
    args = line.split("pyc.instance ", 1)[1].split(" {callee", 1)[0].split(", ")
    return args[-3]


def fed_by_inst(body: str, ssa: str, callee: str) -> bool:
    """True when `ssa` is, or is assigned from, a result of @callee."""
    results = instance_results_of(body, callee)
    seen = set()
    while ssa and ssa not in seen:
        if ssa in results:
            return True
        seen.add(ssa)
        m = re.search(rf"pyc\.assign {re.escape(ssa)}, (%[\w]+)", body)
        ssa = m.group(1) if m else None
    return False


# 8. A bare (width-less) wire must absorb its driver's width, not keep a
# smaller lower bound pushed by a bits() consumer.
#
# Rocket's DMIToTL: `wire addr : UInt; addr <= shl(io.dmi.req.bits.addr, 2)`
# with a consumer `bits(addr, 1, 1)`.  The conn constraint was skipped
# because the bare decl's nominal width (-1) counted as "concrete", so addr
# stayed at the bits()-pushed lower bound of 2 -- every DMI address truncated
# to 2 bits and the debug module never decoded a register (dmactive never
# set, DTM boot handshake stalled forever).
# ---------------------------------------------------------------------------

BARE_WIRE_FIR = """\
FIRRTL version 1.1.0
circuit T :
  module T :
    input clock : Clock
    input reset : UInt<1>
    input a7 : UInt<7>
    output o : UInt<9>
    wire addr : UInt
    addr <= head(cat(a7, UInt<2>("h0")), 9)
    node lo = bits(addr, 1, 1)
    o <= addr
"""


def test_bare_wire_absorbs_driver_width(tmp_path):
    body = func_body(emit(tmp_path, BARE_WIRE_FIR), "T")
    m = re.search(r"(%[\w]+) = pyc\.wire : i9", body)
    assert m, body
    wire = m.group(1)
    assert f"pyc.assign {wire}," in body, body
    # the returned o (i9) must read the same wire, not a 2-bit truncation
    ret = re.search(r"return (.*?) :", body)
    assert ret and wire in ret.group(1), body
    assert "trunc" not in body, body


PROBE_FIR = """
circuit T :
  module T :
    input clock : Clock
    input reset : UInt<1>
    input d : UInt<8>
    output q : UInt<8>
    wire mid : UInt<8>
    reg r : UInt<8>, clock with :
      reset => (reset, UInt<8>("h0"))
    mid <= d
    r <= mid
    q <= r
"""

# Nested bundles and vectors: probe names must keep the flattened leaf path
# ('w.x', 'v[0]', 'r.p') attached to the module name with a single dot.
NESTED_PROBE_FIR = """
FIRRTL version 3.3.0
circuit N :
  module N :
    input clock : Clock
    input reset : UInt<1>
    input io : { a : UInt<8>, b : { c : UInt<4> } }
    output q : UInt<8>
    wire w : { x : UInt<8>, y : UInt<4> }
    wire v : UInt<8>[2]
    wire zero : { p : UInt<8> }
    zero.p <= UInt<8>(0)
    reg r : { p : UInt<8> }, clock with :
      reset => (reset, zero)
    w.x <= io.a
    w.y <= io.b.c
    v[0] <= io.a
    v[1] <= io.a
    r.p <= w.x
    q <= w.x
"""


def probe_names(mlir: str) -> list:
    return re.findall(r'pyc\.name = "([^"]*)"', mlir)


def test_probe_names_selects_matching_leaves(tmp_path):
    """--probe-names attaches pyc.name only to regex-selected wires/regs."""
    mlir = emit(tmp_path, PROBE_FIR,
                extra=("--probe-names", r"T\.(r|mid)$"))
    body = func_body(mlir, "T")
    assert '{pyc.name = "T.r"}' in body, body
    assert '{pyc.name = "T.mid"}' in body, body
    # nothing else gets named
    assert body.count("pyc.name") == 2, body


def test_probe_names_nested_bundle_and_vector(tmp_path):
    mlir = emit(tmp_path, NESTED_PROBE_FIR,
                extra=("--probe-names", r"^N\.(w\.(x|y)|v\[\d\])$"))
    names = probe_names(mlir)
    assert sorted(set(names)) == ["N.v[0]", "N.v[1]", "N.w.x", "N.w.y"], names
    # '<Module>.<leaf-path>' has exactly one separator dot
    assert all(n.startswith("N.") and ".." not in n for n in names), names


def test_probe_names_multiple_matches_and_nonmatches(tmp_path):
    one = emit(tmp_path, NESTED_PROBE_FIR, extra=("--probe-names", r"r\.p$"))
    assert probe_names(one) == ["N.r.p"]
    none = emit(tmp_path, NESTED_PROBE_FIR, extra=("--probe-names", r"^Q\."))
    assert probe_names(none) == []


def test_probe_names_search_is_unanchored(tmp_path):
    # re.search semantics: a pattern need not match the whole field name.
    assert probe_names(emit(tmp_path, NESTED_PROBE_FIR,
                            extra=("--probe-names", "w\\.x"))) == ["N.w.x"]
    # '^' anchors to the module-qualified name, not to the leaf path.
    assert probe_names(emit(tmp_path, NESTED_PROBE_FIR,
                            extra=("--probe-names", "^x$"))) == []


def test_probe_names_only_on_wires_and_regs(tmp_path):
    # '.*' matches every field name; only emittable wire/reg leaves may get
    # an attribute (never clock/reset ports or pyc_clk/pyc_rst tie-offs).
    mlir = emit(tmp_path, PROBE_FIR, extra=("--probe-names", ".*"))
    assert sorted(probe_names(mlir)) == ["T.mid", "T.r"], mlir
    for line in mlir.splitlines():
        if "pyc.name" in line:
            assert "= pyc.wire" in line or "= pyc.reg" in line, line


def test_probe_names_default_off(tmp_path):
    default = emit(tmp_path, PROBE_FIR)
    explicit = emit(tmp_path, PROBE_FIR, extra=("--probe-names", ""))
    assert "pyc.name" not in default
    assert default == explicit


def test_probe_names_invalid_regex_is_cli_error(tmp_path):
    fir = tmp_path / "dut.fir"
    fir.write_text(PROBE_FIR)
    out = tmp_path / "dut.mlir"
    env = {**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"}
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out),
         "--probe-names", "["],
        capture_output=True, text=True, env=env,
    )
    assert proc.returncode == 2, (proc.returncode, proc.stderr)
    assert "invalid regex" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert not out.exists()


FLUSH_PROBE_FIR = """
FIRRTL version 1.1.0
circuit Top :
  module Q :
    input clock : Clock
    input reset : Reset
    input d : UInt<8>
    output q : UInt<8>
    reg r : UInt<8>, clock with :
      reset => (reset, UInt<8>("h0"))
    r <= d
    q <= r

  module Top :
    input clock : Clock
    input reset : Reset
    input flush : UInt<1>
    input d : UInt<8>
    output q : UInt<8>
    inst u of Q
    u.clock <= clock
    u.reset <= or(asUInt(reset), flush)
    u.d <= d
    q <= u.q
"""


def test_probe_names_cover_i1_reset_variant(tmp_path):
    # A child reset driven by data emits an i1-reset variant function; probe
    # naming must reach that function too, not only the base module.
    mlir = emit(tmp_path, FLUSH_PROBE_FIR,
                extra=("--probe-names", r"^Q\.r$"))
    assert "pyc.name" in func_body(mlir, "Q")
    variant = func_body(mlir, "Q_rst_i1")
    assert '{pyc.name = "Q.r"}' in variant, variant
