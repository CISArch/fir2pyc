"""FIRRTL front end entry: firtool to generic dialect MLIR, then the AST."""

from __future__ import annotations

import os
import subprocess
import tempfile

from .ast import Circuit
from .firdialect.to_ast import UnsupportedOpError, to_circuit
from .firdialect.walk import WalkError, read_generic_file

FIRTOOL_ENV = "FIRTOOL"
_FIRTOOL_ARGS = ("--parse-only", "--mlir-print-op-generic")


class FrontendError(Exception):
    """The .fir input could not be converted into the shared AST."""


class FirtoolError(FrontendError):
    """firtool could not turn the input into generic FIRRTL-dialect MLIR."""


def convert(fir_path: str, out_path: str) -> None:
    """Run firtool on a .fir file and write generic FIRRTL-dialect MLIR."""
    exe = os.environ.get(FIRTOOL_ENV) or "firtool"
    try:
        proc = subprocess.run([exe, *_FIRTOOL_ARGS, fir_path, "-o", out_path],
                              capture_output=True, text=True)
    except FileNotFoundError:
        raise FirtoolError(
            f"{exe!r} not found; install CIRCT firtool 1.62.0 and point "
            f"{FIRTOOL_ENV} at it") from None
    if proc.returncode != 0:
        lines = (proc.stderr or proc.stdout).strip().splitlines()
        detail = next((line for line in lines if "error" in line),
                      lines[0] if lines else "no diagnostics")
        raise FirtoolError(f"firtool failed (rc={proc.returncode}): {detail.strip()}")


def load_circuit(fir_path: str) -> Circuit:
    """Parse a .fir file into the shared AST through firtool."""
    with tempfile.TemporaryDirectory(prefix="fir2pyc_") as tmp:
        generic = os.path.join(tmp, "generic.mlir")
        convert(fir_path, generic)
        try:
            return to_circuit(read_generic_file(generic))
        except (WalkError, UnsupportedOpError) as exc:
            raise FrontendError(str(exc)) from exc


def load_circuit_text(text: str) -> Circuit:
    """Parse .fir text held in memory (e.g. after literal rewriting)."""
    with tempfile.TemporaryDirectory(prefix="fir2pyc_") as tmp:
        fir = os.path.join(tmp, "input.fir")
        with open(fir, "w", encoding="utf-8") as f:
            f.write(text)
        return load_circuit(fir)
