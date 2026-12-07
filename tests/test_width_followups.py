"""Bare-width instance ports must take their width from the parent connect."""

from __future__ import annotations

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
        env={"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    return out.read_text()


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
    m = re.search(r"func\.func @Child\(([^)]*)\)", mlir)
    assert m, mlir
    args = [a.strip() for a in m.group(1).split(",")]
    # clock, reset, x, pyc_clk, pyc_rst: x must be 16 bits, not the i1 fallback.
    assert args[2].endswith(": i16"), args
