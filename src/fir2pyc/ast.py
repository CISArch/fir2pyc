"""Module AST shared by the FIRRTL-dialect front end and the lowering.

The dataclasses below are the lowering interface: firdialect.to_ast builds
them from the generic FIRRTL dialect, lower consumes them.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class FirType:
    kind: str            # uint | sint | clock | reset | asyncreset | analog |
                         # bundle | vector | probe
    width: int = 0       # uint/sint/analog
    fields: list = field(default_factory=list)  # bundle: [(name, flip, FirType)]
    elem: Optional["FirType"] = None            # vector
    size: int = 0                                 # vector

    def leaves(self, prefix: str = "") -> list:
        """[(leaf_path, leaf_type, flipped)] flattened depth-first.

        clock/reset leaves keep their own kind; flipped propagates XOR."""
        out = []
        if self.kind in ("uint", "sint", "clock", "reset", "asyncreset",
                         "analog", "probe"):
            out.append((prefix, self, False))
        elif self.kind == "bundle":
            for name, flip, t in self.fields:
                sub = f"{prefix}.{name}" if prefix else f".{name}"
                for path, lt, fl in t.leaves(sub):
                    out.append((path, lt, flip != fl))
        elif self.kind == "vector":
            for i in range(self.size):
                for path, lt, fl in self.elem.leaves(f"{prefix}[{i}]"):
                    out.append((path, lt, fl))
        return out

    def __str__(self) -> str:
        if self.kind == "uint":
            return f"UInt<{self.width}>"
        if self.kind == "sint":
            return f"SInt<{self.width}>"
        if self.kind == "clock":
            return "Clock"
        if self.kind == "reset":
            return "Reset"
        if self.kind == "asyncreset":
            return "AsyncReset"
        if self.kind == "analog":
            return f"Analog<{self.width}>"
        if self.kind == "probe":
            return "Probe"
        if self.kind == "vector":
            return f"{self.elem}[{self.size}]"
        if not self.fields:
            return "{ }"
        parts = [f"{'flip ' if fl else ''}{n} : {t}" for n, fl, t in self.fields]
        return "{ " + ", ".join(parts) + " }"


@dataclass
class Expr:
    kind: str                     # lit | ref | subfield | subindex | subaccess | prim
    value: int = 0                # lit
    width: int = 0                # lit (0 = unknown)
    signed: bool = False          # lit
    name: str = ""                # ref base / subfield name
    base: Optional["Expr"] = None
    index: Optional["Expr"] = None  # subaccess
    idx: int = 0                    # subindex
    op: str = ""                    # prim
    args: list = field(default_factory=list)   # prim expr args
    consts: list = field(default_factory=list)  # prim trailing int args

    def __str__(self) -> str:
        if self.kind == "lit":
            sw = f"{self.width}" if self.width else "?"
            return f"{self.kind[:1]}{sw}=0x{self.value:x}"
        if self.kind == "ref":
            return self.name
        if self.kind == "subfield":
            return f"{self.base}.{self.name}"
        if self.kind == "subindex":
            return f"{self.base}[{self.idx}]"
        if self.kind == "subaccess":
            return f"{self.base}[{self.index}]"
        if self.kind == "prim":
            inner = ", ".join([str(a) for a in self.args] + [str(c) for c in self.consts])
            return f"{self.op}({inner})"
        return "?"


@dataclass
class Port:
    direction: str  # input | output
    name: str
    type: FirType
    loc: str = ""


@dataclass
class Wire:
    name: str
    type: FirType
    loc: str = ""


@dataclass
class Reg:
    name: str
    type: FirType
    clock: Expr
    reset: Optional[Expr] = None   # None for bare reg
    init: Optional[Expr] = None
    loc: str = ""


@dataclass
class Node:
    name: str
    expr: Expr
    loc: str = ""


@dataclass
class Inst:
    name: str
    module: str
    loc: str = ""


@dataclass
class MemDecl:
    name: str
    kind: str      # cmem | smem
    type: FirType
    depth: int
    loc: str = ""


@dataclass
class MemPort:
    portkind: str      # infer | read | write | readwrite | irread | iread
    name: str
    mem: str
    index: Expr
    clock: Expr
    loc: str = ""


@dataclass
class Connect:
    lhs: Expr
    rhs: Expr
    loc: str = ""


@dataclass
class Invalidate:
    expr: Expr
    loc: str = ""


@dataclass
class When:
    cond: Expr
    then: list = field(default_factory=list)
    els: Optional[list] = None
    loc: str = ""


@dataclass
class Skip:
    loc: str = ""


@dataclass
class Module:
    name: str
    ports: list = field(default_factory=list)   # [Port]
    body: list = field(default_factory=list)    # [Stmt], ports excluded
    loc: str = ""
    ext: bool = False                           # extmodule (blackbox)
    defname: str = ""
    params: dict = field(default_factory=dict)  # raw parameter values


@dataclass
class Circuit:
    name: str
    modules: dict = field(default_factory=dict)  # name -> Module (ordered)
