#!/usr/bin/env python3
"""check_instance_result_types.py — every pyc.instance's result types must equal its callee's return types.

pycc rejects an MLIR file whose instance call-sites disagree with the callee signatures
("result type mismatch"). fir2pyc hit that when the planner's view of a `_rst_i1` variant's
outputs went stale across fix-point rounds (fix E in VERIFICATION.md). This is a cheap,
text-level pre-check so that class of error is caught before the pycc run.

It handles the three forms the emitted MLIR uses:
  no result      pyc.instance %a, %b {callee = @X, name = "y"} : (...) -> ()
  one result     %r = pyc.instance ... : (...) -> i1            (bare type, no parentheses)
  many results   %r0, %r1 = pyc.instance ... : (...) -> (i1, i2)
and two callee kinds, `func.func @X(...) [-> T] attributes` and
`pyc.ext_module @X {...} : (...) -> T`.

This is a line-oriented sanity check, not a parser: it assumes one instance per line, which
holds for fir2pyc output. It exits 0 only if every instance was matched against a callee and
none mismatched; anything else is reported in the summary.

Usage: python3 check_instance_result_types.py BoomTrimHarness.mlir
"""
import re
import sys

# Callee signatures. A func.func with no results omits "-> ()" entirely.
FUNC_RE = re.compile(
    r"^\s*func\.func @([A-Za-z0-9_]+)\(.*?\)(?:\s*->\s*(.*?))?\s+attributes\s*\{"
)
EXT_RE = re.compile(r"^\s*pyc\.ext_module @([A-Za-z0-9_]+) \{.*?\} : \(.*?\) -> (.*)$")
# Call sites. Optional SSA result list, then the op; the result type list is everything after
# the functional type's " -> " and runs to end of line.
INST_RE = re.compile(
    r'^\s*(?:%[A-Za-z0-9_]+(?:\s*,\s*%[A-Za-z0-9_]+)*\s*=\s*)?pyc\.instance\b'
    r'.*?\{callee = @([A-Za-z0-9_]+), name = "([^"]+)"\}\s*:.*?\)\s*->\s*(.*)$'
)


def split_types(text: str) -> list:
    """'i1' -> ['i1']; '(i1, i2)' -> ['i1', 'i2']; '()' or '' -> []."""
    text = text.strip()
    if text.startswith("("):
        text = text[1:-1] if text.endswith(")") else text[1:]
    text = text.strip()
    return [t.strip() for t in text.split(",")] if text else []


def main(path: str) -> int:
    with open(path) as f:
        lines = f.readlines()

    rets = {}
    for line in lines:
        m = FUNC_RE.match(line)
        if m:
            rets[m.group(1)] = split_types(m.group(2) or "")
            continue
        m = EXT_RE.match(line)
        if m:
            rets[m.group(1)] = split_types(m.group(2))

    total = bad = unchecked = 0
    for line in lines:
        if "pyc.instance" not in line:
            continue
        m = INST_RE.match(line)
        if not m:
            # A line that mentions pyc.instance but is not a call site we understand.
            if re.match(r"^\s*(?:%[A-Za-z0-9_]+\s*=\s*)?pyc\.instance\b", line):
                unchecked += 1
                if unchecked <= 8:
                    print(f"  UNPARSED call site: {line.strip()[:110]}")
            continue
        total += 1
        callee, iname = m.group(1), m.group(2)
        written = split_types(m.group(3))
        if callee not in rets:
            unchecked += 1
            if unchecked <= 8:
                print(f"  UNCHECKED {iname}: callee @{callee} signature not recognised")
            continue
        if written != rets[callee]:
            bad += 1
            if bad <= 8:
                print(
                    f"  MISMATCH {iname} -> @{callee[:50]}: call {written[:4]} vs callee {rets[callee][:4]}"
                )

    print(
        f"instances={total} result-type mismatches={bad} unchecked={unchecked} "
        f"distinct callees={len(rets)}"
    )
    return 0 if (bad == 0 and unchecked == 0) else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
