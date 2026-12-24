"""Dynamic instance resets must stay exact through the i1-reset variant.

pyc has no i1 -> !pyc.reset cast, so a child module whose reset port is driven
by real 1-bit data (Rocket's `withReset(reset | valid) { ShiftQueue(...) }`)
cannot use its normal !pyc.reset interface.  The lowerer emits a second
function for such modules: the reset port becomes active-high i1 and every
register bound to it folds the flush into D/EN (d = rst ? init : d, en |= rst).
The variant is chosen per instance, so one module can be used with a plain
reset net and with a flush expression at the same time.  Variant functions
hand their i1 reset down, so the closure follows instance connections into
non-leaf modules.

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
ROCKET_FIR = Path.home() / "temp" / "fir" / "rocket_TestHarness_DefaultConfig.fir"


def emit(tmp_path: Path, fir_text: str, extra: tuple[str, ...] = ()):
    """Emit dut.fir; return (mlir text, stderr text)."""
    fir = tmp_path / "dut.fir"
    fir.write_text(fir_text)
    out = tmp_path / "dut.mlir"
    env = {**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"}
    res = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out),
         *extra],
        check=True, capture_output=True, text=True, env=env,
    )
    return out.read_text(), res.stderr


def func_body(mlir: str, name: str) -> str:
    m = re.search(rf"^  func\.func @{re.escape(name)}\(.*?^  \}}$", mlir,
                  re.S | re.M)
    assert m, f"function @{name} not found"
    return m.group(0)


def has_func(mlir: str, name: str) -> bool:
    return re.search(rf"^  func\.func @{re.escape(name)}\(.*?^  \}}$", mlir,
                     re.S | re.M) is not None


def sig(mlir: str, name: str) -> tuple[list[str], list[str]]:
    """(argument types, argument names) of one emitted function."""
    head = mlir[mlir.index(f"func.func @{name}("):]
    m = re.search(rf"func\.func @{re.escape(name)}\((.*?)\)", head, re.S)
    assert m, f"signature @{name} not found"
    types = [t.strip() for t in m.group(1).split(",")]
    m2 = re.search(r"arg_names = \[(.*?)\]", head)
    names = [n.strip().strip('"') for n in m2.group(1).split(",")]
    assert len(types) == len(names), f"@{name}: types/names length mismatch"
    return types, names


def arg_index(mlir: str, name: str, arg: str) -> int:
    _types, names = sig(mlir, name)
    return names.index(arg)


def instances(body: str) -> list[tuple[list[str], str, str]]:
    """[(operands, callee, instance name)] in emission order."""
    out = []
    for m in re.finditer(
            r"pyc\.instance (.*?) \{callee = @([A-Za-z0-9_]+), "
            r'name = "([^"]+)"\}', body):
        out.append(([a.strip() for a in m.group(1).split(",")],
                    m.group(2), m.group(3)))
    return out


def instance_of(body: str, callee: str) -> tuple[list[str], str]:
    for args, cal, _nm in instances(body):
        if cal == callee:
            return args, cal
    raise AssertionError(f"instance of @{callee} not found")


# --- (e) happy path: reset port named `reset`, one dynamic instance --------

FLUSH_FIR = """
circuit Top :
  module Q :
    input clock : Clock
    input reset : Reset
    input en : UInt<1>
    input delta : UInt<8>
    output q : UInt<8>
    reg r : UInt<8>, clock with :
      reset => (reset, UInt<8>("h0"))
    node nxt = add(r, delta)
    when en :
      r <= nxt
    q <= r

  module Top :
    input clock : Clock
    input reset : Reset
    input flush : UInt<1>
    input en : UInt<1>
    input delta : UInt<8>
    output q : UInt<8>
    inst u of Q
    u.clock <= clock
    node fr = or(asUInt(reset), flush)
    u.reset <= fr
    u.en <= en
    u.delta <= delta
    q <= u.q
"""


def test_dynamic_instance_reset_is_a_flush(tmp_path: Path) -> None:
    mlir, _err = emit(tmp_path, FLUSH_FIR)
    top = func_body(mlir, "Top")

    # The plain function keeps its !pyc.reset interface ...
    q_types, q_names = sig(mlir, "Q")
    assert q_types[q_names.index("reset")].endswith("!pyc.reset")
    # ... and a variant carries the same ports with an i1 reset.
    v_types, v_names = sig(mlir, "Q_rst_i1")
    rst_idx = v_names.index("reset")
    assert v_types[rst_idx].endswith("i1"), v_types[rst_idx]
    assert v_types[:rst_idx] == q_types[:rst_idx]

    # The instance must forward the OR expression, not the parent reset.
    args, callee = instance_of(top, "Q_rst_i1")
    assert args[rst_idx] != f"%arg{rst_idx}"
    assert re.search(rf"{re.escape(args[rst_idx])} = pyc\.or ", top)
    assert re.search(r"pyc\.reset_active %arg1 : i1", top)

    # The child register folds the flush into D and EN.
    qv = func_body(mlir, "Q_rst_i1")
    q_rst = f"%arg{rst_idx}"
    assert re.search(rf"pyc\.mux {re.escape(q_rst)},", qv)
    assert re.search(rf"pyc\.or %\w+, {re.escape(q_rst)} : i1, i1 -> i1", qv)


# --- (a) the child reset port is named `rst`, not `reset` ------------------

RST_NAME_FIR = """
circuit Top :
  module Q :
    input clock : Clock
    input rst : Reset
    input en : UInt<1>
    input delta : UInt<8>
    output q : UInt<8>
    reg r : UInt<8>, clock with :
      reset => (rst, UInt<8>("h3"))
    when en :
      r <= add(r, delta)
    q <= r

  module Top :
    input clock : Clock
    input reset : Reset
    input flush : UInt<1>
    input en : UInt<1>
    input delta : UInt<8>
    output q : UInt<8>
    inst u of Q
    u.clock <= clock
    u.rst <= or(asUInt(reset), flush)
    u.en <= en
    u.delta <= delta
    q <= u.q
"""


def test_variant_finds_reset_port_by_kind_not_name(tmp_path: Path) -> None:
    mlir, _err = emit(tmp_path, RST_NAME_FIR)
    top = func_body(mlir, "Top")
    assert has_func(mlir, "Q_rst_i1"), "no variant for a port named rst"
    types, names = sig(mlir, "Q_rst_i1")
    assert types[names.index("rst")].endswith("i1")

    args, _callee = instance_of(top, "Q_rst_i1")
    assert args[names.index("rst")] != f"%arg{names.index('rst')}"
    qv = func_body(mlir, "Q_rst_i1")
    # init h3 selected while the flush is asserted
    assert re.search(r"pyc\.constant 3 : i8", qv)
    assert re.search(r"pyc\.mux %arg1, %\w+,", qv)


# --- (b) plain reset and flush on the same child module ---------------------

MIXED_FIR = """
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
    output q2 : UInt<8>
    inst a of Q
    a.clock <= clock
    a.reset <= reset
    a.d <= d
    inst b of Q
    b.clock <= clock
    b.reset <= or(asUInt(reset), flush)
    b.d <= d
    q <= a.q
    q2 <= b.q
"""


def test_plain_and_flush_uses_of_one_module(tmp_path: Path) -> None:
    mlir, _err = emit(tmp_path, MIXED_FIR)
    top = func_body(mlir, "Top")
    assert has_func(mlir, "Q")
    assert has_func(mlir, "Q_rst_i1")

    ttypes, tnames = sig(mlir, "Top")
    rst_idx = tnames.index("reset")
    plain_args, plain = instance_of(top, "Q")
    assert plain == "Q", "plain-reset use must call the base function"
    assert plain_args[rst_idx] == f"%arg{rst_idx}"
    assert ttypes[rst_idx].endswith("!pyc.reset")

    flush_args, flush_callee = instance_of(top, "Q_rst_i1")
    assert flush_callee == "Q_rst_i1"
    assert flush_args[rst_idx] != f"%arg{rst_idx}"
    assert re.search(rf"{re.escape(flush_args[rst_idx])} = pyc\.or ", top)

    # Both register flavours exist: a hard-reset reg in @Q and a folded one
    # in @Q_rst_i1.
    assert re.search(r"pyc\.reg %arg0, %arg1,", func_body(mlir, "Q"))
    assert re.search(r"pyc\.mux %arg1,", func_body(mlir, "Q_rst_i1"))


# --- (c) non-leaf module: the flush must reach its own children -------------

HIER_FIR = """
circuit Top :
  module Leaf :
    input clock : Clock
    input reset : Reset
    input d : UInt<8>
    output q : UInt<8>
    reg r : UInt<8>, clock with :
      reset => (reset, UInt<8>("h0"))
    r <= d
    q <= r

  module Mid :
    input clock : Clock
    input reset : Reset
    input d : UInt<8>
    output q : UInt<8>
    inst u of Leaf
    u.clock <= clock
    u.reset <= reset
    u.d <= d
    q <= u.q

  module Top :
    input clock : Clock
    input reset : Reset
    input flush : UInt<1>
    input d : UInt<8>
    output q : UInt<8>
    inst m of Mid
    m.clock <= clock
    m.reset <= or(asUInt(reset), flush)
    m.d <= d
    q <= m.q
"""


def test_variant_closure_through_non_leaf_module(tmp_path: Path) -> None:
    mlir, _err = emit(tmp_path, HIER_FIR)
    top = func_body(mlir, "Top")
    assert has_func(mlir, "Mid_rst_i1"), "non-leaf module needs a variant"
    assert has_func(mlir, "Leaf_rst_i1"), "variant must propagate to children"

    types, names = sig(mlir, "Mid_rst_i1")
    rst_idx = names.index("reset")
    assert types[rst_idx].endswith("i1")

    mid_v = func_body(mlir, "Mid_rst_i1")
    leaf_types, leaf_names = sig(mlir, "Leaf_rst_i1")
    leaf_rst = leaf_names.index("reset")
    args, callee = instance_of(mid_v, "Leaf_rst_i1")
    assert callee == "Leaf_rst_i1"
    assert leaf_types[leaf_rst].endswith("i1")
    assert args[leaf_rst] == f"%arg{rst_idx}", (
        "the Mid variant must forward its own i1 reset to the child")


# --- (d) conditional (when-scoped) reset driver ----------------------------

COND_FIR = """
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
    input oreset : Reset
    input sel : UInt<1>
    input d : UInt<8>
    output q : UInt<8>
    inst u of Q
    u.clock <= clock
    u.reset <= reset
    when sel :
      u.reset <= oreset
    u.d <= d
    q <= u.q
"""


def test_conditional_reset_driver_folds_both_nets(tmp_path: Path) -> None:
    mlir, _err = emit(tmp_path, COND_FIR)
    top = func_body(mlir, "Top")
    assert has_func(mlir, "Q_rst_i1")

    types, names = sig(mlir, "Top")
    rst_idx = names.index("reset")
    ores_idx = names.index("oreset")
    sel_idx = names.index("sel")
    args, _callee = instance_of(top, "Q_rst_i1")
    flush = args[rst_idx]
    assert flush.startswith("%"), flush

    # The conditional driver folds into a mux over the two reset nets; the
    # plain reset is the fallback arm.
    m = re.search(
        rf"{re.escape(flush)} = pyc\.mux %\w+, (%.+?), (%.+?) : "
        rf"i1, i1, i1 -> i1", top)
    assert m, f"conditional reset driver was dropped: {flush}"
    arm_t, arm_f = m.group(1), m.group(2)
    assert re.search(rf"{re.escape(arm_t)} = pyc\.reset_active %arg{ores_idx}",
                     top)
    assert re.search(rf"{re.escape(arm_f)} = pyc\.reset_active %arg{rst_idx}",
                     top)
    # ... and the select is the when-condition.
    sel_ssa = re.search(r"pyc\.mux %(\w+),", top).group(1)
    assert sel_ssa == f"arg{sel_idx}", sel_ssa


# --- a non-primary reset port is converted on its own ----------------------

SECONDARY_FIR = """
circuit Top :
  module Dual :
    input clock : Clock
    input reset : Reset
    input areset : Reset
    input d : UInt<8>
    output q : UInt<8>
    reg r : UInt<8>, clock with :
      reset => (areset, UInt<8>("h0"))
    r <= d
    q <= r

  module Top :
    input clock : Clock
    input reset : Reset
    input flush : UInt<1>
    input d : UInt<8>
    output q : UInt<8>
    inst u of Dual
    u.clock <= clock
    u.reset <= reset
    u.areset <= or(asUInt(reset), flush)
    u.d <= d
    q <= u.q
"""


def test_secondary_reset_port_gets_its_own_variant(tmp_path: Path) -> None:
    mlir, _err = emit(tmp_path, SECONDARY_FIR)
    name = "Dual_rst_i1_areset"
    assert has_func(mlir, name), "dynamic reset on the second reset port"
    types, names = sig(mlir, name)
    # only the dynamically driven port becomes i1; the plain one keeps its net
    assert types[names.index("areset")].endswith("i1")
    assert types[names.index("reset")].endswith("!pyc.reset")

    top = func_body(mlir, "Top")
    args, callee = instance_of(top, name)
    assert callee == name
    assert args[names.index("reset")] == f"%arg{names.index('reset')}"
    assert args[names.index("areset")] != f"%arg{names.index('areset')}"
    qv = func_body(mlir, name)
    assert re.search(r"pyc\.mux %arg2,", qv)


@pytest.mark.skipif(
    not ROCKET_FIR.exists() or os.environ.get("F2P_ROCKET_FULL") != "1",
    reason="needs the full Rocket FIR (~1 min emit); set F2P_ROCKET_FULL=1")
def test_rocket_fq_reset_is_dynamic(tmp_path: Path) -> None:
    """Real design: Frontend.fq's reset is `reset | io.cpu.req.valid`."""
    mlir, _err = emit(tmp_path, ROCKET_FIR.read_text())
    fe = func_body(mlir, "Frontend")
    args, callee = instance_of(fe, "ShiftQueue_rst_i1")
    assert callee == "ShiftQueue_rst_i1"
    q = func_body(mlir, "ShiftQueue_rst_i1")
    assert "pyc.mux " + args[1] in q


# --- (h) variant closure through an OUTPUT port (BOOM ClockGroupAggregator) --
#
# Diplomacy's ClockGroupAggregator is a pure pass-through: `auto.in` is the
# design reset and `auto.out` hands it to every clock group.  Driven by i1
# data at the top (UInt<1> reset), the variant used to return the pyc_rst
# tie-off on `auto.out` -- there is no i1 -> !pyc.reset cast -- silently
# detaching every downstream domain (ibus/pbus/mbus in ExampleRocketSystem).

PASS_THROUGH_FIR = """
circuit Top :
  module Leaf :
    input clock : Clock
    input reset : Reset
    input d : UInt<8>
    output q : UInt<8>
    reg r : UInt<8>, clock with :
      reset => (reset, UInt<8>("h0"))
    r <= d
    q <= r

  module Agg :
    input clock : Clock
    input auto_in : { reset : Reset}
    output auto_out : { reset : Reset}
    wire w : { reset : Reset}
    w is invalid
    w <= auto_in
    auto_out <= w

  module Top :
    input clock : Clock
    input reset : UInt<1>
    input flush : UInt<1>
    input d : UInt<8>
    output q : UInt<8>
    inst a of Agg
    a.clock <= clock
    node fr = or(reset, flush)
    a.auto_in.reset <= fr
    inst u of Leaf
    u.clock <= clock
    u.reset <= a.auto_out.reset
    u.d <= d
    q <= u.q
"""


def test_variant_closure_through_output_port(tmp_path: Path) -> None:
    mlir, _err = emit(tmp_path, PASS_THROUGH_FIR)
    assert has_func(mlir, "Agg_rst_i1_auto_in_reset"), "pass-through needs a variant"
    # The variant's reset-typed OUTPUT follows its converted input: i1, not
    # !pyc.reset, and it returns the forwarded i1 rather than the tie-off.
    vtypes, vnames = sig(mlir, "Agg_rst_i1_auto_in_reset")
    rst_in = vnames.index("auto_inreset")
    assert vtypes[rst_in].endswith("i1")
    head = mlir[mlir.index("func.func @Agg_rst_i1_auto_in_reset("):]
    m = re.search(r"func\.func @Agg_rst_i1_auto_in_reset\(.*?\) -> (.*?) attributes", head, re.S)
    assert m and m.group(1).strip() == "i1", (
        "the variant must return auto_out.reset as i1 data, "
        f"got {m.group(1).strip() if m else '?'}")
    av = func_body(mlir, "Agg_rst_i1_auto_in_reset")
    m = re.search(r"return (.*) : i1", av)
    assert m and m.group(1).strip() == f"%arg{rst_in}", (
        "the variant must forward its own i1 reset to auto_out, "
        f"got {m.group(1).strip() if m else '?'}")
    # ... so the consumer behind the pass-through becomes a variant too and
    # receives the i1 net, never the parent's pyc_rst tie-off.
    assert has_func(mlir, "Leaf_rst_i1"), "closure must cross the output port"
    top = func_body(mlir, "Top")
    args, callee = instance_of(top, "Leaf_rst_i1")
    assert callee == "Leaf_rst_i1"
    ltypes, lnames = sig(mlir, "Leaf_rst_i1")
    leaf_rst = lnames.index("reset")
    assert ltypes[leaf_rst].endswith("i1")
    aargs, _acallee = instance_of(top, "Agg_rst_i1_auto_in_reset")
    aouts = re.search(r"pyc\.instance .*?name = \"a\"\} : \(.*?\) -> (.*?)\n",
                      top, re.S)
    assert aouts and aouts.group(1).strip() == "i1", (
        "the pass-through instance's result must be typed i1")
    # Leaf's reset operand must be the Agg result, not the trailing pyc_rst.
    a_inst = re.search(r"(%v\d+) = pyc\.instance .*?name = \"a\"\}", top)
    assert a_inst, "Agg instance op not found"
    assert args[leaf_rst] == a_inst.group(1), (
        "Leaf's reset must come from the Agg variant's i1 output, "
        f"got {args[leaf_rst]}")


# Two pass-throughs in series: Top -> Agg2 -> Agg -> Leaf.  The planner only
# learns that Agg's output is i1 once Leaf's variant exists, and then that
# Agg2's output is i1 once Agg's variant exists, so the i1-output facts arrive
# in different fix-point rounds.  Every pyc.instance result type must still
# agree with what its callee actually returns (pycc rejects the module
# otherwise), which is what the stale-snapshot bug violated.
CASCADE_FIR = """
circuit Top :
  module Leaf :
    input clock : Clock
    input reset : Reset
    input d : UInt<8>
    output q : UInt<8>
    reg r : UInt<8>, clock with :
      reset => (reset, UInt<8>("h0"))
    r <= d
    q <= r

  module Agg :
    input clock : Clock
    input auto_in : { reset : Reset}
    output auto_out : { reset : Reset}
    wire w : { reset : Reset}
    w is invalid
    w <= auto_in
    auto_out <= w

  module Agg2 :
    input clock : Clock
    input auto_in : { reset : Reset}
    output auto_out : { reset : Reset}
    inst a of Agg
    a.clock <= clock
    a.auto_in <= auto_in
    auto_out <= a.auto_out

  module Top :
    input clock : Clock
    input reset : UInt<1>
    input flush : UInt<1>
    input d : UInt<8>
    output q : UInt<8>
    inst a of Agg2
    a.clock <= clock
    node fr = or(reset, flush)
    a.auto_in.reset <= fr
    inst u of Leaf
    u.clock <= clock
    u.reset <= a.auto_out.reset
    u.d <= d
    q <= u.q
"""


def _result_types_match_callees(mlir: str) -> list[str]:
    """Every pyc.instance's written result types vs. its callee's return."""
    rets = {}
    for m in re.finditer(r"^  func\.func @([A-Za-z0-9_]+)\(.*?\) -> (.*?) attributes",
                         mlir, re.M):
        rets[m.group(1)] = [t.strip() for t in
                            m.group(2).strip().strip("()").split(",")]
    bad = []
    for m in re.finditer(
            r"pyc\.instance .*?\{callee = @([A-Za-z0-9_]+), name = \"([^\"]+)\"\} "
            r": \([^)]*\) -> (.*?)\n", mlir, re.S):
        callee, iname = m.group(1), m.group(2)
        written = [t.strip() for t in m.group(3).strip().strip("()").split(",")]
        if callee in rets and written != rets[callee]:
            bad.append(f"{iname} -> @{callee}: call-site {written} vs callee {rets[callee]}")
    return bad


def test_instance_result_types_match_callee_signatures(tmp_path: Path) -> None:
    mlir, _err = emit(tmp_path, CASCADE_FIR)
    assert has_func(mlir, "Agg_rst_i1_auto_in_reset")
    assert has_func(mlir, "Agg2_rst_i1_auto_in_reset"), "second-level closure"
    bad = _result_types_match_callees(mlir)
    assert not bad, "pyc.instance result types disagree with callee:\n  " + "\n  ".join(bad)
