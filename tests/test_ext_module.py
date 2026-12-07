"""FIRRTL extmodule -> pyc.ext_module / pyc.instance emission."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"

FIR = """\
FIRRTL version 1.1.0
circuit E :
  extmodule plusarg_reader :
    output out : UInt<32>
    parameter FORMAT = "tilelink_timeout=%d"
    parameter WIDTH = 32
    parameter DEFAULT = 0

  extmodule EICG_wrapper :
    input in : Clock
    input test_en : UInt<1>
    input en : UInt<1>
    output out : Clock

  extmodule SimDTM :
    input clk : Clock
    input reset : UInt<1>
    output debug : { req : { flip ready : UInt<1>, valid : UInt<1>, bits : { addr : UInt<7>, data : UInt<32>, op : UInt<2>}}, flip resp : { flip ready : UInt<1>, valid : UInt<1>, bits : { data : UInt<32>, resp : UInt<2>}}}
    output exit : UInt<32>

  module E :
    input clock : Clock
    input reset : UInt<1>
    output o1 : UInt<32>
    output o2 : UInt<32>
    inst gg of EICG_wrapper
    gg.in <= clock
    gg.test_en <= UInt<1>(0h0)
    gg.en <= UInt<1>(0h1)
    inst pr of plusarg_reader
    inst dd of SimDTM
    dd.clk <= gg.out
    dd.reset <= reset
    dd.debug.req.ready <= UInt<1>(0h0)
    dd.debug.resp.valid <= UInt<1>(0h0)
    dd.debug.resp.bits.data <= UInt<32>(0h0)
    dd.debug.resp.bits.resp <= UInt<2>(0h0)
    o1 <= pr.out
    o2 <= dd.exit
"""


def emit(tmp_path: Path) -> str:
    fir = tmp_path / "dut.fir"
    fir.write_text(FIR)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "--top", "E",
         "-o", str(out)],
        capture_output=True, text=True,
        env={"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    return out.read_text()


def test_extmodule_declarations_and_instances(tmp_path):
    mlir = emit(tmp_path)
    assert "pyc.ext_module @plusarg_tilelink_timeout" in mlir
    assert "pyc.ext_module @EICG_wrapper" in mlir
    assert "pyc.ext_module @SimDTM" in mlir
    assert "callee = @plusarg_tilelink_timeout" in mlir
    assert "callee = @EICG_wrapper" in mlir
    assert "callee = @SimDTM" in mlir
    # ext outputs are real SSA results, not stubbed constants
    line = next(l for l in mlir.splitlines() if "callee = @plusarg_tilelink_timeout" in l)
    assert re.search(r"%\w+ = pyc.instance", line)


def test_ext_clock_output_is_preserved(tmp_path):
    mlir = emit(tmp_path)
    line = next(l for l in mlir.splitlines() if "callee = @SimDTM" in l)
    first = line.split("pyc.instance ", 1)[1].split(",", 1)[0].strip()
    assert first.startswith("%"), line
    assert first != "%arg0", line


def test_stub_extmodules_bypass(tmp_path):
    fir = tmp_path / "dut.fir"
    fir.write_text(FIR)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "--top", "E",
         "--stub-extmodules", "-o", str(out)],
        capture_output=True, text=True,
        env={"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    text = out.read_text()
    assert "pyc.ext_module" not in text
    assert "callee = @SimDTM" not in text
    assert "pyc.constant" in text
