"""A literal sub-access index must lower exactly like a static index.

FIRRTL 1.x (Chisel 3.5, e.g. rocket-chip 3aa01f8 as used by the ESSENT demo)
writes a constant vector index as a sub-access:

    sectored_entries[UInt<1>("h0")][0].valid[idx] <= UInt<1>("h1")

while FIRRTL 2+ writes the static `sectored_entries[0][0].valid[idx]`.  The
lowering expects every dynamic index to precede the static links of an access
chain, so the legacy spelling used to die with

    fir2pyc: error: bad index [0] at sectored_entries[0].valid

The front end therefore folds a literal-indexed `firrtl.subaccess` into a
`firrtl.subindex`.  An index past the end of the vector keeps its dynamic
meaning and must not be folded.

Run with:  PYTHONPATH=src python -m pytest tests -q
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"

# FIRRTL >= 3.0 rejects the string-encoded literal ("h5"), < 2.4 rejects the
# radix one (0h5), so each header gets its own spelling.
LEGACY, MODERN = "FIRRTL version 1.1.0", "FIRRTL version 3.3.0"


def lit(head: str, width: int, value: int) -> str:
    return (f'UInt<{width}>("h{value:x}")' if head == LEGACY
            else f"UInt<{width}>(0h{value:x})")


def emit(tmp_path: Path, name: str, body: str) -> str:
    fir = tmp_path / f"{name}.fir"
    fir.write_text(body)
    out = tmp_path / f"{name}.mlir"
    env = {**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"}
    subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out)],
        check=True, capture_output=True, text=True, env=env,
    )
    return out.read_text()


# A literal index in front of `[1].valid[idx]`: the shape that used to fail.
CHAIN = """\
{head}
circuit Dut :
  module Dut :
    input clock : Clock
    input reset : UInt<1>
    input idx : UInt<2>
    input we : UInt<1>
    input sel : UInt<3>
    output o : UInt<1>

    reg ents : {{ tag : UInt<4>, valid : UInt<1>[4] }}[8][1], clock
    when we :
      ents{k0}[1].valid[idx] <= {one}
      ents{k0}[1].tag <= {five}
    node hit = or(ents{k0}[1].valid[0], ents{k0}[1].valid[1])
    node pick = ents{k0}[sel].valid[2]
    o <= or(hit, pick)
"""


def chain(head: str, k0: str) -> str:
    return CHAIN.format(head=head, k0=k0, one=lit(head, 1, 1),
                        five=lit(head, 4, 5))


def test_legacy_literal_subaccess_matches_static_index(tmp_path):
    legacy = emit(tmp_path, "legacy", chain(LEGACY, f"[{lit(LEGACY, 1, 0)}]"))
    static = emit(tmp_path, "static", chain(MODERN, "[0]"))
    assert legacy == static


READ = """\
{head}
circuit Dut :
  module Dut :
    input clock : Clock
    input reset : UInt<1>
    input a : UInt<4>[3]
    input sel : UInt<2>
    output o : UInt<4>

    o <= a[{index}]
"""


def read(tmp_path: Path, name: str, index: str) -> str:
    return emit(tmp_path, name, READ.format(head=LEGACY, index=index))


def test_dynamic_subaccess_stays_dynamic(tmp_path):
    dyn = read(tmp_path, "dyn", "sel")
    lit1 = read(tmp_path, "lit1", lit(LEGACY, 2, 1))
    assert "pyc.mux" in dyn          # selected by `sel`
    assert "pyc.mux" not in lit1     # a[1] is a plain wire


def test_out_of_range_literal_index_is_not_folded(tmp_path):
    """a[3] on a 3-element vector selects nothing; folding it to a static
    index would fail with `bad index`."""
    out = read(tmp_path, "oob", lit(LEGACY, 2, 3))
    assert "pyc.mux" in out
