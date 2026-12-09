"""fir2pyc check: golden evalfir vs the pycc C++ model (needs PYCC)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"

COUNTER = """\
FIRRTL version 1.1.0
circuit Counter :
  module Counter :
    input clock : Clock
    input reset : Reset
    input en : UInt<1>
    output out : UInt<8>

    reg value : UInt<8>, clock with :
      reset => (reset, UInt<8>("h0"))
    when en :
      value <= add(value, UInt<8>("h1"))
    out <= value
"""


@pytest.mark.skipif(not os.environ.get("PYCC"),
                    reason="set PYCC to a pycc binary to run the check")
def test_check_matches_golden(tmp_path):
    fir = tmp_path / "counter.fir"
    fir.write_text(COUNTER)
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "check", str(fir),
         "--module", "Counter", "--cycles", "40",
         "--workdir", str(tmp_path / "w")],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "PASS Counter: MATCH over 39 compared cycles" in proc.stdout, proc.stdout


# a zero reset literal declares a register that never resets
UNRESET_COUNTER = COUNTER.replace('reset => (reset, UInt<8>("h0"))',
                                  'reset => (UInt<8>("h0"), value)')


@pytest.mark.skipif(not os.environ.get("PYCC"),
                    reason="set PYCC to a pycc binary to run the check")
def test_check_unreset_register(tmp_path):
    fir = tmp_path / "counter.fir"
    fir.write_text(UNRESET_COUNTER)
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "check", str(fir),
         "--module", "Counter", "--cycles", "40",
         "--workdir", str(tmp_path / "w")],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
