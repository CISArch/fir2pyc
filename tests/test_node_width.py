"""Node materialisation must not narrow a value below its resolved width.

A FIRRTL `node` declares no type, so the lowerer's inferred type is only a
guess.  For bare-`UInt` roots (Rocket's `mem_reg_pc` is one) that guess falls
back to 32 bits while the *value* is genuinely 40 bits wide, and the
materialisation step used to narrow the value to the guessed width.  On
Rocket's next-PC adder that produced

    add   : i41, i41 -> i41        # correct 40-bit sum
    trunc : i41 -> i33             # narrowed to the guessed type width
    extract[31:0] : i33 -> i32
    sext  : i32 -> i40             # bit31 replicated into the PC high byte

so every PC >= 0x8000_0000 became 0xFF80_xxxx and the core took an
instruction access fault on its second fetch.  The fix widens to
`max(inferred, resolved)` instead of truncating.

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

# The shape is specific to Rocket's 40-bit PC, so the regression is pinned on
# the real design when it is available (~15 s for one module).
ROCKET_FIR = Path.home() / "temp" / "fir" / "rocket_TestHarness_DefaultConfig.fir"


def func_body(mlir: str, name: str) -> str:
    m = re.search(rf"^  func\.func @{name}\(.*?^  \}}$", mlir, re.S | re.M)
    assert m, f"function @{name} not found"
    return m.group(0)


@pytest.mark.skipif(not ROCKET_FIR.exists(),
                    reason=f"Rocket FIRRTL fixture not present ({ROCKET_FIR})")
def test_rocket_next_pc_keeps_40_bits(tmp_path):
    out = tmp_path / "rocket.mlir"
    subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(ROCKET_FIR),
         "--module", "Rocket", "-o", str(out)],
        check=True, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    body = out.read_text()

    # The next-PC adder itself (regression guard for the earlier arith fix).
    assert re.search(r"pyc\.add %\w+, %\w+ : i41, i41 -> i41", body), \
        "next-PC adder lost its 40-bit width"

    # The node in front of it must not narrow the sum back down.
    assert ": i41 -> i33" not in body, (
        "node materialisation truncated a 40-bit value to the inferred type "
        "width (i33); the PC high byte will be bit31-replicated"
    )
    # ... instead `tail(sum, 1)` slices the 41-bit sum to 40 bits directly.
    assert re.search(r"pyc\.extract %\w+ \{lsb = 0, msb = 39\} : i41 -> i40",
                     body), "tail(add(pc, off), 1) is not a 40-bit slice"


@pytest.mark.skipif(not ROCKET_FIR.exists(),
                    reason=f"Rocket FIRRTL fixture not present ({ROCKET_FIR})")
def test_axi4ram_byte_assembly_keeps_8_bit_narrowing(tmp_path):
    """Dual criterion for the width-inference fix (see the module docstring).

    The AXI RAM assembles one 64-bit beat from 8 byte lanes; every lane must be
    narrowed to 8 bits before the concat (`trunc i64 -> i8`).  An earlier
    attempt to fix the PC by never narrowing during node materialisation fixed
    the PC but dropped exactly these 8 truncations, so the concat became
    `concat i128/i256/i512` + `trunc<64,512>` and only byte0 survived.  Any
    width fix must keep both properties.
    """
    out = tmp_path / "axi4ram.mlir"
    subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(ROCKET_FIR),
         "--module", "AXI4RAM", "-o", str(out)],
        check=True, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"},
    )
    body = out.read_text()
    narrowing = len(re.findall(r"pyc\.trunc %\w+ : i64 -> i8", body))
    assert narrowing == 8, (
        f"expected 8 byte-lane narrowings, got {narrowing}; the 64-bit beat "
        "assembly will collapse to byte0")
