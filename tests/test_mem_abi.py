"""byte_mem ABI (6 operands) and single-counted stats."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
ROCKET_FIR = Path.home() / "temp" / "fir" / "rocket_TestHarness_DefaultConfig.fir"

EXT_FIR = """\
FIRRTL version 1.1.0
circuit E :
  extmodule BlackBox :
    input clock : Clock
    input in : UInt<8>
    output out : UInt<8>

  module E :
    input clock : Clock
    input in : UInt<8>
    output out : UInt<8>
    inst b of BlackBox
    b.clock <= clock
    b.in <= in
    out <= b.out
"""


def run_emit(tmp_path: Path, fir_text: str, extra: tuple[str, ...] = ()):
    fir = tmp_path / "dut.fir"
    fir.write_text(fir_text)
    out = tmp_path / "dut.mlir"
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out),
         *extra],
        capture_output=True, text=True,
        env={"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stderr
    return out.read_text(), proc.stdout + proc.stderr


def test_stats_are_counted_once(tmp_path):
    _mlir, log = run_emit(tmp_path, EXT_FIR)
    m = re.search(r"\[stats\] extmod_inst=(\d+)", log)
    assert m, log
    assert m.group(1) == "1", log


@pytest.mark.skipif(not ROCKET_FIR.exists(),
                    reason=f"Rocket FIRRTL fixture not present ({ROCKET_FIR})")
def test_byte_mem_has_six_operands(tmp_path):
    fir = tmp_path / "rocket.fir"
    fir.write_text(ROCKET_FIR.read_text())
    out = tmp_path / "axi4ram.mlir"
    subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir),
         "--module", "AXI4RAM", "-o", str(out)],
        check=True, capture_output=True, text=True,
        env={"PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    text = out.read_text()
    lines = [ln for ln in text.splitlines() if "pyc.byte_mem" in ln]
    assert lines, "no pyc.byte_mem emitted"
    for ln in lines:
        ops = ln.split("pyc.byte_mem ", 1)[1].split(" {", 1)[0]
        assert len([o for o in ops.split(",") if o.strip()]) == 6, ln
