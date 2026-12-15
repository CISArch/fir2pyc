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


# an unconditional dynamic-index write: w[idx].go is driven at the top level
DYN_WRITE = """\
FIRRTL version 1.1.0
circuit Dyn :
  module Dyn :
    input idx : UInt<1>
    input go : UInt<1>
    output oa : UInt<1>
    output ob : UInt<1>

    wire w : { go : UInt<1>}[2]
    w[0].go <= UInt<1>("h0")
    w[1].go <= UInt<1>("h0")
    w[idx].go <= go
    oa <= w[0].go
    ob <= w[1].go
"""


def test_top_level_dynamic_index_write_is_emitted(tmp_path):
    import re
    import subprocess
    import sys
    from pathlib import Path

    src = Path(__file__).resolve().parents[1] / "src"
    fir = tmp_path / "dyn.fir"
    fir.write_text(DYN_WRITE)
    out = tmp_path / "dyn.mlir"
    subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out)],
        check=True, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(src), "PATH": "/usr/bin:/bin"},
    )
    # the index comparison must reach the mux select, not be folded away
    assert re.search(r"= pyc\.(eq|not) ", out.read_text()), out.read_text()


@pytest.mark.skipif(not os.environ.get("PYCC"),
                    reason="set PYCC to a pycc binary to run the check")
def test_check_top_level_dynamic_index_write(tmp_path):
    fir = tmp_path / "dyn.fir"
    fir.write_text(DYN_WRITE)
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "check", str(fir),
         "--module", "Dyn", "--cycles", "4",
         "--workdir", str(tmp_path / "w")],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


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
