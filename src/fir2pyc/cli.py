"""fir2pyc command-line entry points."""

from __future__ import annotations

import argparse
import re
import sys
import threading


def _note(kind, detail):
    print(f"[{kind}] {detail}", file=sys.stderr)


def run_with_big_stack(fn, stack_bytes=512 * 1024 * 1024):
    """Run fn() on a worker thread with a large C stack and a raised
    recursion limit, so deep recursion (e.g. lowering deep mux chains via
    _resolve_value/_fold_driver) does not hit RecursionError.

    Returns fn()'s return value; any exception is re-raised on the caller
    thread with its original traceback.
    """
    box = {}

    def _target():
        # Must run inside the worker: setrecursionlimit is per-thread on
        # Python >= 3.12 (global on older versions, which also works).
        sys.setrecursionlimit(300_000)
        try:
            box["ret"] = fn()
        except BaseException as exc:  # noqa: BLE001 - re-raised below
            box["exc"] = exc

    prev = threading.stack_size(stack_bytes)
    try:
        th = threading.Thread(target=_target, name="fir2pyc-big-stack")
        th.start()
    finally:
        threading.stack_size(prev)
    th.join()
    if "exc" in box:
        raise box["exc"]
    return box.get("ret")


def _probe_names(text: str) -> str:
    """Validate --probe-names at argparse time so a bad regex is a CLI error."""
    try:
        re.compile(text)
    except re.error as exc:
        raise argparse.ArgumentTypeError(
            f"invalid regex {text!r}: {exc}") from None
    return text


def _csv(text: str) -> tuple:
    return tuple(x.strip() for x in text.split(",") if x.strip())


def cmd_parse(args: argparse.Namespace) -> int:
    from .fir_to_ast import FrontendError, load_circuit

    try:
        circuit = load_circuit(args.fir)
    except FrontendError as exc:
        print(f"fir2pyc: error: {exc}", file=sys.stderr)
        return 2
    n_mod = len(circuit.modules)
    n_stmt = sum(len(m.body) + len(m.ports) for m in circuit.modules.values())
    print(f"OK circuit {circuit.name}: {n_mod} modules, {n_stmt} statements")
    if args.verbose:
        for m in circuit.modules.values():
            print(f"  module {m.name}: {len(m.ports)} ports, {len(m.body)} stmts")
    return 0


def cmd_emit_mlir(args: argparse.Namespace) -> int:
    from .firdialect.to_ast import UnsupportedOpError, to_circuit
    from .firdialect.walk import WalkError, read_generic_file
    from .lower import lower_circuit

    try:
        circuit = to_circuit(read_generic_file(args.mlir))
    except (WalkError, UnsupportedOpError) as exc:
        print(f"fir2pyc: error: {exc}", file=sys.stderr)
        return 2

    target = args.module or args.top or circuit.name
    if target not in circuit.modules:
        print(f"module {target!r} not found", file=sys.stderr)
        return 1

    def _work() -> str:
        return lower_circuit(circuit, target, note=_note,
                             orphan_width_fallback=(False if args.strict_widths else None),
                             stub_oversized_mems=args.stub_oversized_mems,
                             mem_reg_bank_cap=args.mem_reg_bank_cap,
                             probe_names=args.probe_names,
                             stub_extmodules=args.stub_extmodules,
                             keep_extmodules=args.keep_extmodules,
                             ext_registered=args.ext_registered)

    text = run_with_big_stack(_work)
    with open(args.out, "w") as f:
        f.write(text)
    print(f"OK wrote {args.out} ({text.count(chr(10))} lines)")
    return 0


def cmd_emit(args: argparse.Namespace) -> int:
    from .fir_to_ast import FrontendError, load_circuit, load_circuit_text
    from .literal_rewrite import (LiteralRewriteError, parse_rules,
                                  rewrite_literals)
    from .lower import LowerError, lower_circuit

    class _TopNotFound(Exception):
        pass

    try:
        rules = parse_rules(getattr(args, "rewrite_literal", None) or [])
    except LiteralRewriteError as exc:
        print(f"fir2pyc: error: {exc}", file=sys.stderr)
        return 2

    def _parse_input():
        # Literal rewrites happen on the in-memory source text, so the input
        # file is untouched and the no-flag path is unchanged.
        if not rules:
            return load_circuit(args.fir)
        with open(args.fir, encoding="utf-8") as f:
            text = f.read()
        text = rewrite_literals(text, rules, warn=lambda m: _note("warn", m))
        for rule in rules:
            if not rule.hits:
                _note("warn", f"--rewrite-literal: no literal matching "
                              f"{rule.old_text!r} in {args.fir}")
        return load_circuit_text(text)

    def _work() -> str:
        # Whole emit flow (parse + lowering) runs on the big-stack thread.
        circuit = _parse_input()
        expose_ext = []
        for item in (args.expose_ext or []):
            for tok in item.split(","):
                tok = tok.strip()
                if tok:
                    expose_ext.append(tok)
        if args.module:
            return lower_circuit(circuit, args.module, note=_note,
                                 orphan_width_fallback=(False if args.strict_widths else None),
                                 stub_oversized_mems=args.stub_oversized_mems,
                                 mem_reg_bank_cap=args.mem_reg_bank_cap,
                                 probe_names=args.probe_names,
                                 stub_extmodules=args.stub_extmodules,
                                 keep_extmodules=args.keep_extmodules,
                                 ext_registered=args.ext_registered,
                                 expose_ext=expose_ext)
        top = args.top or circuit.name
        if top not in circuit.modules:
            raise _TopNotFound(top)
        return lower_circuit(circuit, top, note=_note,
                             orphan_width_fallback=(False if args.strict_widths else None),
                             stub_oversized_mems=args.stub_oversized_mems,
                             mem_reg_bank_cap=args.mem_reg_bank_cap,
                             probe_names=args.probe_names,
                             stub_extmodules=args.stub_extmodules,
                             keep_extmodules=args.keep_extmodules,
                             ext_registered=args.ext_registered,
                             expose_ext=expose_ext)

    try:
        text = run_with_big_stack(_work)
    except _TopNotFound as exc:
        print(f"top module {exc.args[0]!r} not found", file=sys.stderr)
        return 1
    except (FrontendError, LowerError) as exc:
        print(f"fir2pyc: error: {exc}", file=sys.stderr)
        return 2 if isinstance(exc, FrontendError) else 1
    with open(args.out, "w") as f:
        f.write(text)
    n_lines = text.count("\n")
    print(f"OK wrote {args.out} ({n_lines} lines)")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    from .eqcheck import run as eqcheck_run

    return eqcheck_run(args)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="fir2pyc",
                                 description="FIRRTL -> pyc MLIR importer")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("parse", help="parse a .fir file and report statistics")
    p.add_argument("fir", help="input .fir file")
    p.add_argument("-v", "--verbose", action="store_true")
    p.set_defaults(func=cmd_parse)

    p = sub.add_parser("emit", help="lower to pyc textual MLIR")
    p.add_argument("fir", help="input .fir file")
    p.add_argument("-o", "--out", required=True, help="output .mlir path")
    p.add_argument("--top", help="top module name (default: circuit name)")
    p.add_argument("--module", help="lower a single module standalone")
    p.add_argument("--strict-widths", action="store_true",
                   help="error on unresolved widths instead of defaulting to 1")
    p.add_argument("--stub-extmodules", action="store_true",
                   help="emit constant stubs for FIRRTL extmodules (bypass black boxes)")
    p.add_argument("--keep-extmodules", type=_csv, default=(),
                   help="with --stub-extmodules: comma-separated extmodule names "
                        "(or their pyc symbols) to emit as pyc.ext_module "
                        "instead of constant stubs")
    p.add_argument("--ext-registered", type=_csv, default=(),
                   help="comma-separated extmodule names (or their pyc symbols) "
                        "whose outputs are all registered: declares every output "
                        "free of same-cycle dependence on every input")
    p.add_argument("--stub-oversized-mems", action="store_true",
                   help="stub memories deeper than the bank limit (reads 0)")
    p.add_argument("--mem-reg-bank-cap", type=int, default=64,
                   help="depth (entries) below which memories become "
                        "register banks; deeper ones become pyc.async_mem_nm")
    p.add_argument("--rewrite-literal", action="append", default=[],
                   metavar="OLD=NEW",
                   help="replace whole literal tokens in the input .fir "
                        "before parsing (repeatable); OLD/NEW are literals such "
                        "as h10040, 0h1f, 42 or 0b101, and NEW may be a typed "
                        "literal to widen the result, e.g. "
                        'h10040=UInt<32>("h80000000")')
    p.add_argument("--probe-names", type=_probe_names, default="",
                   metavar="REGEX",
                   help="attach pyc.name to wires/regs whose "
                        "'<Module>.<leaf-path>' matches REGEX (unanchored "
                        "re.search; use ^...$ to anchor). pycc exposes named "
                        "values as ProbeRegistry fields (eager with pycc "
                        "--observe-named=all); empty (default) names nothing")
    p.add_argument("--expose-ext", action="append", default=[],
                   help="extmodule name or defname (repeatable or comma-separated) "
                        "whose non-clock ports are lifted to top-level ports "
                        "(e.g. --expose-ext SimDTM)")
    p.set_defaults(func=cmd_emit)

    p = sub.add_parser("emit-mlir",
                       help="lower FIRRTL-dialect MLIR (firtool --parse-only)")
    p.add_argument("mlir", help="input FIRRTL-dialect .mlir file")
    p.add_argument("-o", "--out", required=True, help="output .mlir path")
    p.add_argument("--top", help="top module name (default: circuit name)")
    p.add_argument("--module", help="lower a single module standalone")
    p.add_argument("--strict-widths", action="store_true",
                   help="error on unresolved widths instead of defaulting to 1")
    p.add_argument("--stub-extmodules", action="store_true",
                   help="emit constant stubs for FIRRTL extmodules")
    p.add_argument("--keep-extmodules", type=_csv, default=(),
                   help="with --stub-extmodules: comma-separated extmodule names "
                        "(or their pyc symbols) to emit as pyc.ext_module "
                        "instead of constant stubs")
    p.add_argument("--ext-registered", type=_csv, default=(),
                   help="comma-separated extmodule names (or their pyc symbols) "
                        "whose outputs are all registered: declares every output "
                        "free of same-cycle dependence on every input")
    p.add_argument("--stub-oversized-mems", action="store_true",
                   help="stub memories deeper than the bank limit (reads 0)")
    p.add_argument("--mem-reg-bank-cap", type=int, default=64,
                   help="depth (entries) below which memories become "
                        "register banks")
    p.add_argument("--probe-names", type=_probe_names, default="",
                   metavar="REGEX",
                   help="attach pyc.name to wires/regs matching REGEX")
    p.set_defaults(func=cmd_emit_mlir)

    p = sub.add_parser("check", help="cycle-accurate equivalence check: "
                       "evalfir golden vs pycc C++ model")
    p.add_argument("fir", help="input .fir file")
    p.add_argument("--module", required=True,
                   help="module to check (leaf modules: no inst; with the "
                        "default --vs evalfir also no mem)")
    p.add_argument("--cycles", type=int, default=20,
                   help="simulation cycles (default 20; cycle 0 is a reset "
                        "cycle and is not compared for regreset modules)")
    p.add_argument("--seed", type=int, default=1,
                   help="random stimulus seed (default 1)")
    p.add_argument("--logic-depth", type=int, default=1024,
                   help="pycc --logic-depth passthrough (default 1024; "
                        "flattened mux/decode chains can exceed the old "
                        "hardcoded 96)")
    p.add_argument("--inputs",
                   help="comma-separated substrings: only input leaves "
                        "whose MLIR name matches one get random stimulus, "
                        "others are driven 0 (large-IO modules)")
    p.add_argument("--vs", choices=("evalfir", "reg-bank"),
                   default="evalfir",
                   help="reference for the comparison. evalfir (default): the "
                        "Python golden evaluator, leaf modules only. reg-bank: "
                        "the same module lowered a second time with every "
                        "memory forced into a bank of registers, for modules "
                        "whose memories are lowered to pyc.async_mem_nm "
                        "(the golden evaluator refuses any module with a "
                        "memory). Both models get identical stimulus through "
                        "the same driver and every output leaf is compared "
                        "cycle by cycle")
    p.add_argument("--golden-only", action="store_true",
                   help="run only the evalfir golden evaluator and dump the "
                        "cycle-by-cycle value trace (no pycc/C++ comparison; "
                       "evalfir mode only)")
    p.add_argument("--pyc-rst-reset", action="store_true",
                   help="drive the trailing pyc_rst tie-off from the module "
                        "reset instead of constant 0 (flows that lower design "
                        "resets onto pyc_rst)")
    p.add_argument("--max-print", type=int, default=5,
                   help="max mismatching cycle/ports to print (default 5)")
    p.add_argument("--workdir",
                   help="work directory for MLIR/C++ artifacts "
                        "(default: fresh dir under /tmp)")
    p.set_defaults(func=cmd_check)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
