"""--rewrite-literal: whole-token literal substitution in the input .fir.

The rewrite must only touch complete FIRRTL literal lexemes: identifiers,
comments and longer literals (h1 inside h10/h10040) stay intact.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))

from fir2pyc.literal_rewrite import (  # noqa: E402
    LiteralRewriteError,
    parse_rules,
    rewrite_literals,
)

FIR = """circuit Top :
  module Top :
    input clk : Clock
    output out : UInt<8>
    out <= UInt<8>("h10")
"""

TICK = chr(96)  # FIRRTL escaped-identifier delimiter


def rewrite(text: str, *specs: str, warn=None) -> str:
    return rewrite_literals(text, parse_rules(list(specs)), warn=warn)


def run_emit(tmp_path: Path, fir_text: str, extra=()):
    """Run the emit CLI; returns (proc, mlir text, fir path)."""
    fir = tmp_path / "dut.fir"
    fir.write_text(fir_text)
    out = tmp_path / "dut.mlir"
    env = {**os.environ, "PYTHONPATH": str(SRC), "PATH": "/usr/bin:/bin"}
    proc = subprocess.run(
        [sys.executable, "-m", "fir2pyc.cli", "emit", str(fir), "-o", str(out),
         *extra],
        capture_output=True, text=True, env=env,
    )
    return proc, (out.read_text() if out.exists() else ""), fir


def constants(mlir: str) -> list:
    return [(int(v), int(w)) for v, w in
            re.findall(r"pyc\.constant (-?\d+) : i(\d+)", mlir)]


# ---------------------------------------------------------------------------
# token semantics
# ---------------------------------------------------------------------------

def test_exact_literal_is_replaced():
    src = '    out <= UInt<8>("h10")\n'
    assert rewrite(src, "h10=h20") == '    out <= UInt<8>("h20")\n'


def test_shorter_old_does_not_touch_longer_tokens():
    src = ('    a <= UInt<8>("h1")\n'
           '    b <= UInt<8>("h10")\n'
           '    c <= UInt<8>("h100")\n'
           '    d <= UInt<17>("h10040")\n')
    out = rewrite(src, "h1=h2")
    assert out == ('    a <= UInt<8>("h2")\n'
                   '    b <= UInt<8>("h10")\n'
                   '    c <= UInt<8>("h100")\n'
                   '    d <= UInt<17>("h10040")\n')


def test_identifiers_are_not_touched():
    src = ("    wire h10 : UInt<8>\n"
           '    h10 <= UInt<8>("h10")\n'
           f"    node {TICK}h10{TICK} = h10\n")
    out = rewrite(src, "h10=h20")
    assert out == ("    wire h10 : UInt<8>\n"
                   '    h10 <= UInt<8>("h20")\n'
                   f"    node {TICK}h10{TICK} = h10\n")


def test_comments_are_not_touched():
    src = ("    ; h10 -> h20 belongs to the design comments\n"
           '    a <= UInt<8>("h10") ; keep h10 here\n')
    out = rewrite(src, "h10=h20")
    assert out == ("    ; h10 -> h20 belongs to the design comments\n"
                   '    a <= UInt<8>("h20") ; keep h10 here\n')


def test_multiple_rules_and_repeated_occurrences():
    src = ('    a <= UInt<8>("h10")\n'
           '    b <= UInt<8>("h10")\n'
           '    c <= UInt<8>("hf")\n')
    rules = parse_rules(["h10=h20", "hf=h1f"])
    out = rewrite_literals(src, rules)
    assert out == ('    a <= UInt<8>("h20")\n'
                   '    b <= UInt<8>("h20")\n'
                   '    c <= UInt<8>("h1f")\n')
    assert [r.hits for r in rules] == [2, 1]


def test_missing_old_leaves_text_alone():
    msgs = []
    src = '    a <= UInt<8>("h10")\n'
    assert rewrite(src, "h7=h8", warn=msgs.append) == src
    assert msgs == []  # the CLI reports unused rules, the rewriter does not


def test_bare_literal_tokens_are_rewritten():
    assert rewrite("    a <= UInt<8>(0h10)\n", "h10=h20") == \
        "    a <= UInt<8>(0h20)\n"
    assert rewrite('    a <= UInt<8>("h10")\n', '"h10"="h20"') == \
        '    a <= UInt<8>("h20")\n'


def test_decimal_and_binary_literals():
    src = ('    a <= UInt<8>(42)\n'
           '    b <= UInt<8>(0b1010)\n'
           '    c <= UInt<8>(0d42)\n')
    src += '    d <= UInt<8>("d42")\n'
    out = rewrite(src, "42=43", "0b1010=0b0101")
    assert out == ('    a <= UInt<8>(43)\n'
                   '    b <= UInt<8>(0b101)\n'
                   '    c <= UInt<8>(43)\n'
                   '    d <= UInt<8>("d43")\n')


def test_widths_indices_and_field_names_are_not_literals():
    src = ('    wire w : UInt<8>[4]\n'
           '    a <= w[3]\n'
           '    b <= UInt<8>("h3")\n')
    # 8 / 4 / 3 are width and index tokens, not values
    assert rewrite(src, "8=9", "3=2", "4=5") == src


def test_primop_constants_are_literals():
    # bits(w, 4, 0) takes integer arguments, which are literals in FIRRTL
    assert rewrite("    a <= bits(w, 4, 0)\n", "4=5") == "    a <= bits(w, 5, 0)\n"


def test_typed_new_replaces_the_enclosing_typed_literal():
    src = '    x <= UInt<17>("h10040")\n'
    out = rewrite(src, 'h10040=UInt<32>("h80000000")')
    assert out == '    x <= UInt<32>("h80000000")\n'


def test_plain_new_that_does_not_fit_warns():
    msgs = []
    src = '    x <= UInt<17>("h10040")\n'
    out = rewrite(src, "h10040=h80000000", warn=msgs.append)
    assert out == '    x <= UInt<17>("h80000000")\n'
    assert any("does not fit UInt<17>" in m for m in msgs)


def test_unlexable_lines_warn_and_are_left_alone():
    msgs = []
    src = '    a <= UInt<8>("h10")\n    b <= 5 % 3\n'
    out = rewrite(src, "h10=h20", warn=msgs.append)
    assert out == '    a <= UInt<8>("h20")\n    b <= 5 % 3\n'
    assert any("could not be tokenized" in m for m in msgs)


def test_idempotent():
    src = ('    a <= UInt<8>("h10")\n'
           '    b <= UInt<8>("h20")\n'
           '    c <= UInt<8>(0b1010)\n')
    specs = ["h10=h20", "0b1010=0b0101"]
    once = rewrite_literals(src, parse_rules(specs))
    twice = rewrite_literals(once, parse_rules(specs))
    assert once == twice


# ---------------------------------------------------------------------------
# argument handling
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("spec, fragment", [
    ("h10", "expects OLD=NEW"),
    ("=h20", "empty OLD"),
    ("h10=", "empty NEW"),
    ("0x10=h20", "not a FIRRTL literal"),
    ("h10=zz", "not a FIRRTL literal"),
    ("h10=UInt<8>(zz)", "not a valid typed literal"),
    ('h10=UInt<8>("h1ff")', "does not fit UInt<8>"),
])
def test_bad_specs_raise(spec, fragment):
    with pytest.raises(LiteralRewriteError) as exc:
        parse_rules([spec])
    assert fragment in str(exc.value)


def test_duplicate_old_raises():
    with pytest.raises(LiteralRewriteError, match="appears in both"):
        parse_rules(["h10=h20", "0h10=h30"])


def test_bad_spec_exits_without_traceback(tmp_path):
    proc, mlir, _ = run_emit(tmp_path, FIR, ["--rewrite-literal", "h10"])
    assert proc.returncode == 2
    assert "expects OLD=NEW" in proc.stderr
    assert "Traceback" not in proc.stderr
    assert mlir == ""


# ---------------------------------------------------------------------------
# end to end
# ---------------------------------------------------------------------------

def test_emit_reproducer_h1_does_not_hit_h10(tmp_path):
    """The original bug: h1=h2 turned UInt<8>("h10") into 32."""
    proc, mlir, _ = run_emit(tmp_path, FIR, ["--rewrite-literal", "h1=h2"])
    assert proc.returncode == 0
    assert constants(mlir) == [(16, 8)]
    assert "no literal matching 'h1'" in proc.stderr


def test_emit_rewrites_the_matching_literal(tmp_path):
    proc, mlir, _ = run_emit(tmp_path, FIR, ["--rewrite-literal", "h10=h20"])
    assert proc.returncode == 0
    assert constants(mlir) == [(32, 8)]


def test_emit_without_flag_is_unchanged_and_read_only(tmp_path):
    base, mlir_base, fir = run_emit(tmp_path, FIR)
    ident, mlir_ident, _ = run_emit(tmp_path, FIR,
                                    ["--rewrite-literal", "h10=h10"])
    assert (base.returncode, ident.returncode) == (0, 0)
    assert mlir_base == mlir_ident
    assert fir.read_text() == FIR
    assert constants(mlir_base) == [(16, 8)]


def test_emit_typed_new_widens_the_reset_vector(tmp_path):
    fir = """circuit Top :
  module Top :
    input clk : Clock
    output out : UInt<32>
    out <= UInt<17>("h10040")
"""
    proc, mlir, _ = run_emit(
        tmp_path, fir, ["--rewrite-literal", 'h10040=UInt<32>("h80000000")'])
    assert proc.returncode == 0
    assert constants(mlir) == [(0x80000000, 32)]
