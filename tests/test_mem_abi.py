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
def test_async_mem_nm_ports(tmp_path):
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
    lines = [ln for ln in text.splitlines() if "pyc.async_mem_nm" in ln]
    assert lines, "no pyc.async_mem_nm emitted"
    for ln in lines:
        assert "rd_ports = 1" in ln and "wr_ports = 1" in ln, ln


PARTIAL_FIR = """\
FIRRTL version 1.1.0
circuit M :
  module M :
    input clock : Clock
    input reset : UInt<1>
    input en0 : UInt<1>
    input en1 : UInt<1>
    input waddr : UInt<2>
    input d0 : UInt<8>
    input d1 : UInt<8>
    input raddr : UInt<2>
    output q0 : UInt<8>
    output q1 : UInt<8>

    smem m : { a : UInt<8>, b : UInt<8>} [4]

    read mport r = m[raddr], clock
    write mport w0 = m[waddr], clock
    write mport w1 = m[waddr], clock
    when en0 :
      w0.a <= d0
    when en1 :
      w1.b <= d1
    q0 <= r.a
    q1 <= r.b
"""


def test_mem_port_writing_other_field_keeps_leaf(tmp_path):
    # each write port drives one leaf: 2 leaves x 4 entries address decodes
    text, _ = run_emit(tmp_path, PARTIAL_FIR)
    decode = [ln for ln in text.splitlines()
              if re.search(r"= pyc\.eq %arg\d+, %v\d+ : i2, i2 -> i1", ln)]
    assert len(decode) == 8, len(decode)
