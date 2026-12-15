#!/usr/bin/env python3
"""Split firtool --parse-only MLIR into self-contained per-module files."""

import argparse
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

FIRTOOL = "/home/lidongzhe/.local/opt/firtool-1.62.0/bin/firtool"
REPO = Path(__file__).resolve().parent.parent

DECL_RE = re.compile(r"^    firrtl\.(module|extmodule)\b[^{]*?@([A-Za-z_][\w$]*)")
INSTANCE_RE = re.compile(r"firrtl\.instance\b.*@([A-Za-z_][\w$]*)")
# Op names may carry result lists and dotted sub-ops (chirrtl.memoryport.access).
OP_RE = re.compile(
    r"^\s*(?:%[\w.$]+(?::\d+)?\s*(?:,\s*%[\w.$]+(?::\d+)?\s*)*=\s*)?"
    r"((?:firrtl|chirrtl|seq)\.[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)"
)
CIRCUIT_RE = re.compile(r'firrtl\.circuit\s+"([^"]+)"')

PRIMOPS = (
    "add sub mul div rem and or xor not neg cat bits tail pad head shl shr dshl dshr "
    "eq neq lt leq gt geq mux asUInt asSInt cvt"
).split()


def brace_delta(line):
    """Net brace change of a line, ignoring string literals."""
    depth = 0
    quoted = escaped = False
    for ch in line:
        if quoted:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                quoted = False
        elif ch == '"':
            quoted = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
    return depth


class Decl:
    def __init__(self, kind, name, lines, index):
        self.kind = kind
        self.name = name
        self.lines = lines
        self.index = index
        self.refs = sorted(
            {m.group(1) for line in lines if (m := INSTANCE_RE.search(line))}
        )
        self.ops = Counter(
            m.group(1) for line in lines if (m := OP_RE.match(line))
        )
        self.text = "\n".join(lines)

    @property
    def primops(self):
        return sum(
            n for op, n in self.ops.items() if op.split(".", 1)[1] in PRIMOPS
        )


def run_firtool(firtool, fir, mlir):
    """Cache the --parse-only dump in /tmp; reuse it when it already exists."""
    mlir = Path(mlir)
    if not mlir.exists():
        subprocess.run([firtool, "--parse-only", fir, "-o", str(mlir)], check=True)
    return mlir.read_text()


def parse_circuit(text):
    lines = text.splitlines()
    m = CIRCUIT_RE.search(text)
    circuit = m.group(1) if m else "Circuit"
    decls = []
    i = 0
    while i < len(lines):
        hit = DECL_RE.match(lines[i])
        if not hit:
            i += 1
            continue
        depth, start = 0, i
        while i < len(lines):
            depth += brace_delta(lines[i])
            i += 1
            if depth <= 0:
                break
        decls.append(Decl(hit.group(1), hit.group(2), lines[start:i], start))
    return circuit, decls


def closure(by_name, root, max_depth):
    """Root module plus its module/extmodule references, at most max_depth deep."""
    chosen, seen = [], set()

    def visit(name, level):
        decl = by_name.get(name)
        if name in seen or decl is None:
            return
        seen.add(name)
        chosen.append(decl)
        if level < max_depth:
            for ref in decl.refs:
                visit(ref, level + 1)

    visit(root, 0)
    return sorted(chosen, key=lambda d: d.index)


def render(circuit, decls):
    body = [line for decl in decls for line in decl.lines]
    return "\n".join(
        ["module {", '  firrtl.circuit "%s" {' % circuit, *body, "  }", "}"]
    ) + "\n"


def split(args):
    if not args.fir and not args.mlir:
        sys.exit("split mode needs --fir or --mlir")
    version = args.version or Path(args.fir or args.mlir).stem
    outdir = Path(args.outdir) if args.outdir else REPO / "tests/fixtures/firdialect" / version
    if args.fir:
        mlir = args.mlir or f"/tmp/firdialect-{version}.mlir"
        text = run_firtool(args.firtool, args.fir, mlir)
    else:
        text = Path(args.mlir).read_text()

    circuit, decls = parse_circuit(text)
    by_name = {d.name: d for d in decls}
    targets = [d.name for d in decls if d.kind == "module"] if args.all else (
        args.select.split(",") if args.select else []
    )
    if not targets:
        sys.exit("split mode needs --select Name[,Name...] or --all")

    outdir.mkdir(parents=True, exist_ok=True)
    written = 0
    for name in targets:
        decl = by_name.get(name)
        if decl is None or decl.kind != "module":
            print(f"skip {name}: not a module", file=sys.stderr)
            continue
        chosen = closure(by_name, name, args.max_depth)
        text_out = render(circuit, chosen)
        lines, size = text_out.count("\n"), len(text_out)
        if lines > args.max_lines or size > args.max_bytes:
            print(
                f"skip {name}: {lines} lines / {size} bytes over limit", file=sys.stderr
            )
            continue
        (outdir / f"{name}.mlir").write_text(text_out)
        written += 1
    print(f"{written} fixture(s) in {outdir}")


def stat_table(decls, by_name, circuit, args):
    rows = []
    for decl in decls:
        if decl.kind != "module":
            continue
        chosen = closure(by_name, decl.name, args.max_depth)
        text = render(circuit, chosen)
        rows.append(
            (
                len(text.splitlines()),
                len(text),
                decl,
                len(chosen) - 1,
            )
        )
    rows.sort(key=lambda row: (row[0], row[2].name))
    print("lines bytes deps name flags")
    for lines, size, decl, deps in rows:
        flags = []
        if "firrtl.reg" in decl.ops and "firrtl.when" in decl.ops:
            flags.append("reg+when")
        if any("flip" in line for line in decl.lines if "in %" in line):
            flags.append("flip-port")
        if "firrtl.wire" in decl.ops:
            flags.append("wire")
        if deps:
            flags.append("instance")
        if any(op.startswith("chirrtl.") for op in decl.ops):
            flags.append("mem")
        if "firrtl.subaccess" in decl.ops:
            flags.append("subaccess")
        density = decl.primops / max(len(decl.lines), 1)
        flags.append(f"primops={decl.primops}/{density:.2f}")
        print(f"{lines:5d} {size:5d} {deps:4d} {decl.name} {', '.join(flags)}")


def count_ops(paths):
    counter = Counter()
    for path in paths:
        for line in Path(path).read_text().splitlines():
            hit = OP_RE.match(line)
            if hit:
                counter[hit.group(1)] += 1
    return counter


def inventory(args):
    """Op table for two --parse-only dumps, cross-referenced with the fixtures."""
    labels, counts = [], []
    for spec in args.mlir:
        label, _, path = spec.partition("=")
        if not path:
            label, path = Path(label).stem, label
        labels.append(label)
        counts.append(count_ops([path]))
    fixtures = [
        count_ops(sorted((REPO / "tests/fixtures/firdialect" / label).glob("*.mlir")))
        for label in labels
    ]
    ops = sorted(
        set(counts[0]) | set(counts[1]),
        key=lambda op: (-(counts[0][op] + counts[1][op]), op),
    )
    print(f"| op | {labels[0]} | {labels[1]} | fixtures | note |")
    print("| --- | ---: | ---: | --- | --- |")
    for op in ops:
        where = [label for label, c in zip(labels, fixtures) if c[op]]
        note = "3.3.0 only" if not counts[0][op] else ""
        print(
            f"| \`{op}\` | {counts[0][op] or '-'} | {counts[1][op] or '-'} | "
            f"{', '.join(where) or '-'} | {note} |"
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)

    p = sub.add_parser("split", help="write one file per module")
    p.add_argument("--fir", help="FIRRTL source; its firtool output is cached in /tmp")
    p.add_argument("--mlir", help="reuse an existing --parse-only MLIR dump")
    p.add_argument("--version", help="fixture subdirectory name, defaults to the FIR stem")
    p.add_argument("--firtool", default=FIRTOOL)
    p.add_argument("--outdir")
    p.add_argument("--select", help="comma separated module names")
    p.add_argument("--all", action="store_true", help="every module that fits")
    p.add_argument("--list", action="store_true", help="print per-module size and features")
    p.add_argument("--max-depth", type=int, default=3, help="reference closure depth")
    p.add_argument("--max-lines", type=int, default=400)
    p.add_argument("--max-bytes", type=int, default=40 * 1024)
    p.set_defaults(func=split)

    p = sub.add_parser("inventory", help="op counts for MLIR dumps and fixtures")
    p.add_argument("--mlir", nargs=2, required=True, metavar=("FIRST_MLIR", "SECOND_MLIR"))
    p.set_defaults(func=inventory)

    args = parser.parse_args(argv)
    if args.func is split and args.list:
        if not args.mlir:
            sys.exit("--list needs --mlir")
        circuit, decls = parse_circuit(Path(args.mlir).read_text())
        stat_table(decls, {d.name: d for d in decls}, circuit, args)
        return
    args.func(args)


if __name__ == "__main__":
    main()
