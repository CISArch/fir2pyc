"""fir2pyc check: golden evalfir vs the pycc C++ model (needs PYCC)."""

from __future__ import annotations

import os
import re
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


# a bare reg fed by the reset port: the one-cycle power-on pulse Rocket's
# HellaCache uses to flush its metadata array after reset
POWER_ON = """\
FIRRTL version 1.1.0
circuit PowerOn :
  module PowerOn :
    input clock : Clock
    input reset : Reset
    input en : UInt<1>
    output pulse : UInt<1>
    output latched : UInt<1>

    reg seen : UInt<1>, clock
    seen <= asUInt(reset)
    reg flag : UInt<1>, clock with :
      reset => (reset, UInt<1>("h0"))
    when seen :
      flag <= UInt<1>("h1")
    reg hold : UInt<1>, clock
    when or(en, asUInt(reset)) :
      hold <= asUInt(reset)
    pulse <= flag
    latched <= hold
"""

# a conditional bare reg that never looks at reset keeps the power-up-0 init
COUNT_ONLY = """\
FIRRTL version 1.1.0
circuit Count :
  module Count :
    input clock : Clock
    input reset : Reset
    input en : UInt<1>
    output cnt : UInt<4>

    reg count : UInt<4>, clock
    when en :
      count <= add(count, UInt<4>("h1"))
    cnt <= count
"""


def _emit(tmp_path, text: str) -> str:
    fir = tmp_path / "dut.fir"
    fir.write_text(text)
    out = tmp_path / "dut.mlir"
    subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out)],
        check=True, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    return out.read_text()


def _regs(mlir: str) -> list[tuple[str, str, str, str]]:
    """(q, en, next, init) of every pyc.reg, in operand order."""
    return [(m[0], m[3], m[4], m[5]) for m in re.findall(
        r"(%\w+) = pyc\.reg (%\w+), (%\w+), (%\w+), (%\w+), (%\w+) : i\d+",
        mlir)]


def test_bare_reg_init_follows_next(tmp_path):
    mlir = _emit(tmp_path, POWER_ON)
    regs = _regs(mlir)
    assert len(regs) == 3, regs
    # seen: unconditional load, init is the next wire itself
    assert any(init == nw for _q, _en, nw, init in regs), regs
    # flag: real reset, init is a constant
    assert any(re.search(rf"{init} = pyc\.constant ", mlir) for init in
               (init for _q, _en, _nw, init in regs)), regs
    # hold: conditional load that reads reset, init = en ? next : q
    q, en, nw, init = next(r for r in regs if r[3] != r[2]
                           and f"pyc.assign {r[3]}, " in mlir)
    assert re.search(
        rf"(%\w+) = pyc\.mux {en}, {nw}, {q} : i1, i1, i1 -> i1\n"
        rf"  pyc\.assign {init}, \1 : i1", mlir), regs


def test_conditional_bare_reg_without_reset_read_keeps_init0(tmp_path):
    mlir = _emit(tmp_path, COUNT_ONLY)
    (q, en, nw, init), = _regs(mlir)
    assert re.search(rf"{init} = pyc\.constant 0 : i4", mlir), (q, en, nw, init)


@pytest.mark.skipif(not os.environ.get("PYCC"),
                    reason="set PYCC to a pycc binary to run the check")
def test_check_bare_reg_with_pyc_rst_reset(tmp_path):
    """Bare regs must keep tracking their D tree while pyc_rst is asserted."""
    fir = tmp_path / "power_on.fir"
    fir.write_text(POWER_ON)
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "check", str(fir),
         "--module", "PowerOn", "--cycles", "40", "--pyc-rst-reset",
         "--workdir", str(tmp_path / "w")],
        capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "PASS PowerOn: MATCH" in proc.stdout, proc.stdout
