"""Width-inference follow-ups: bare ports, conditional drivers, compares."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"


def emit(tmp_path: Path, fir_text: str) -> str:
    fir = tmp_path / "dut.fir"
    fir.write_text(fir_text)
    out = tmp_path / "dut.mlir"
    subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out)],
        check=True, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    return out.read_text()


def func_body(mlir: str, name: str) -> str:
    m = re.search(rf"^  func\.func @{name}\(.*?^  \}}$", mlir, re.S | re.M)
    assert m, f"function @{name} not found"
    return m.group(0)


def func_args(mlir: str, name: str) -> dict:
    """Argument SSA/type token per FIRRTL port leaf, in signature order."""
    m = re.search(rf"func\.func @{name}\(([^)]*)\)[^\n]*"
                  r"arg_names = \[([^\]]*)\]", mlir)
    assert m, f"function @{name} not found"
    args = [a.strip() for a in m.group(1).split(",")]
    names = re.findall(r'"([^"]+)"', m.group(2))
    return dict(zip(names, args))


BARE_PORT_FIR = """\
FIRRTL version 1.1.0
circuit T :
  module Child :
    input clock : Clock
    input reset : UInt<1>
    input x : UInt
    output y : UInt<8>
    y <= x

  module T :
    input clock : Clock
    input reset : UInt<1>
    input d : UInt<16>
    output q : UInt<8>
    inst c of Child
    c.clock <= clock
    c.reset <= reset
    c.x <= d
    q <= c.y
"""


def test_widthless_instance_input_takes_driver_width(tmp_path):
    mlir = emit(tmp_path, BARE_PORT_FIR)
    args = func_args(mlir, "Child")
    # x must be 16 bits, not the i1 orphan fallback.
    assert args["x"].endswith(": i16"), args


# ---------------------------------------------------------------------------
# A conditional driver's implicit else is the register's current value, not
# constant 0.  A constant-true when makes the enable constant 1, so the
# mux's false arm is the only thing keeping the hold semantics.
# ---------------------------------------------------------------------------

COND_REG_FIR = """\
FIRRTL version 1.1.0
circuit T :
  module T :
    input clock : Clock
    input reset : UInt<1>
    input d : UInt<8>
    output q : UInt<8>
    reg r : UInt<8>, clock
    when UInt<1>("h1") :
      r <= d
    q <= r
"""


def test_conditional_reg_holds_current_value(tmp_path):
    body = func_body(emit(tmp_path, COND_REG_FIR), "T")
    reg = re.search(r"^\s*(%\w+) = pyc\.reg", body, re.M).group(1)
    zeros = set(re.findall(r"^\s*(%\w+) = pyc\.constant 0 : i8", body, re.M))
    muxes = re.findall(
        r"pyc\.mux (%\w+), (%\w+), (%\w+) : i1, i8, i8 -> i8", body)
    assert muxes, body
    # The folded next-value must fall back to the register's Q output.
    assert any(false == reg for _sel, _true, false in muxes), body
    # A constant-0 false arm would clobber the register hold.
    assert not any(false in zeros for _sel, _true, false in muxes), body


# ---------------------------------------------------------------------------
# Bulk-connecting a bundle whose child port fields are widthless: each child
# leaf takes its width from the same residual field of the parent value.
# ---------------------------------------------------------------------------

BUNDLE_BULK_FIR = """\
FIRRTL version 1.1.0
circuit T :
  module Child :
    input clock : Clock
    input reset : UInt<1>
    input io : { x : UInt, y : UInt<4> }
    output z : UInt<8>
    z <= UInt<8>("h0")

  module T :
    input clock : Clock
    input reset : UInt<1>
    input d : UInt<16>
    output q : UInt<8>
    inst c of Child
    wire w : { x : UInt<16>, y : UInt<4> }
    w.x <= d
    w.y <= UInt<4>("h0")
    c.clock <= clock
    c.reset <= reset
    c.io <= w
    q <= c.z
"""


def test_bundle_bulk_connect_descends_residual_path(tmp_path):
    args = func_args(emit(tmp_path, BUNDLE_BULK_FIR), "Child")
    # io.x is widthless in Child; the parent bulk connect carries i16 for it
    # while io.y keeps its declared i4.
    assert args["iox"].endswith(": i16"), args
    assert args["ioy"].endswith(": i4"), args


# ---------------------------------------------------------------------------
# A widthless aggregate field stored through a memory port must take its
# width from the write data, not default to 1.
# ---------------------------------------------------------------------------

BARE_MEM_PORT_FIR = """\
FIRRTL version 3.3.0
circuit T :
  module Child :
    input clock : Clock
    input reset : UInt<1>
    input req : { m : UInt[1] }
    output resp : { m : UInt[1] }
    cmem ram : { m : UInt[1] } [1]
    wire idx : UInt<1>
    idx <= UInt<1>(0)
    infer mport w = ram[idx], clock
    w.m <= req.m
    infer mport r = ram[idx], clock
    resp <= r

  module Sink :
    input clock : Clock
    input reset : UInt<1>
    input in : { m : UInt[1] }
    output out : UInt<16>
    out <= UInt<16>(0)

  module T :
    input clock : Clock
    input reset : UInt<1>
    input d : UInt<16>
    output q : UInt<16>
    inst c of Child
    inst s of Sink
    wire req : { m : UInt<16>[1] }
    req.m[0] <= d
    c.clock <= clock
    c.reset <= reset
    c.req <= req
    s.clock <= clock
    s.reset <= reset
    s.in <= c.resp
    q <= s.out
"""


def test_bare_memory_field_takes_write_data_width(tmp_path):
    body = func_body(emit(tmp_path, BARE_MEM_PORT_FIR), "Child")
    assert re.search(r"func\.func @Child\([^)]*\)\s*->\s*i16\b", body), body
