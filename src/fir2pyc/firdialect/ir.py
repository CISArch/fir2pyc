"""Parsed form of the FIRRTL dialect of MLIR (firtool --parse-only output)."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class FirType:
    kind: str          # uint | sint | clock | reset | asyncreset | bundle | vector
    width: int = -1    # uint/sint: -1 when the dialect leaves the width unspecified
    fields: list = field(default_factory=list)   # bundle: [(name, flip, FirType)]
    elem: Optional["FirType"] = None             # vector
    size: int = -1                               # vector


@dataclass
class Op:
    name: str                                     # e.g. "firrtl.reg"
    results: list = field(default_factory=list)    # SSA names, '%' stripped
    operands: list = field(default_factory=list)   # SSA names, '%' stripped
    operand_types: list = field(default_factory=list)  # [FirType], parallel to operands
    type: Optional[FirType] = None                 # type printed after ':'
    attrs: dict = field(default_factory=dict)
    regions: list = field(default_factory=list)    # list[list[Op]]
    line: int = 0
    text: str = ""                                # op text, for diagnostics


@dataclass
class PortDecl:
    direction: str      # in | out
    name: str
    type: FirType


@dataclass
class ModuleDecl:
    name: str
    ports: list = field(default_factory=list)       # [PortDecl]
    ops: list = field(default_factory=list)         # [Op]
    private: bool = False
    line: int = 0
    ext: bool = False
    defname: str = ""
    params: dict = field(default_factory=dict)


@dataclass
class CircuitDecl:
    name: str
    modules: list = field(default_factory=list)      # [ModuleDecl]
    source: str = ""