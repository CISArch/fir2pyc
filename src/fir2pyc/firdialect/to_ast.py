"""Map the FIRRTL dialect IR onto the shared fir2pyc.ast module AST.

The lowering pipeline consumes that AST, so only the dataclasses have to be
rebuilt from the dialect.  Translation is allow-list only: _HANDLERS
holds one handler per supported op and every other op raises
UnsupportedOpError, so new ops are added one at a time, driven by those errors.

Ops without hardware meaning are mapped explicitly: firrtl.printf and
firrtl.assert are dropped and firrtl.skip becomes Skip.  firrtl.invalidvalue is
a value with no AST counterpart, so it becomes a zero literal of the result
width, matching the connect-to-zero the textual front end derives from
invalidate.  chirrtl.* memory ops are outside the allow-list for now.
"""

import re

from ..ast import (
    Circuit, Connect, Expr, FirType, Inst, Invalidate, MemDecl, MemPort, Module,
    Node, Port, Reg, Skip, When, Wire,
)
from .ir import CircuitDecl, Op

_DIRECTIONS = {"in": "input", "out": "output",
               "input": "input", "output": "output"}

_SSA = r'%(?:"[^"]*"|[A-Za-z_$][\w$.\-]*)'
_NAME = r'(?:"[^"]*"|[A-Za-z_$][\w$.\-]*)'

_BITS_RE = re.compile(r"firrtl\.bits\s+" + _SSA + r"\s+(\d+)\s+to\s+(\d+)")
_AMOUNT_RE = re.compile(r"firrtl\.(?:head|tail|pad)\s+" + _SSA + r"\s*,\s*(\d+)")
_CONST_RE = re.compile(r"firrtl\.(?:const|constant)\s+(-?\d+)")
_INST_RE = re.compile(r"firrtl\.instance\s+(" + _NAME + r")\s")
_SYMBOL_RE = re.compile(r'@("?"[^"]*"?)')
_BRACKET_RE = re.compile(r"\[([^\]]*)\]")
_IPORT_RE = re.compile(r"\b(?:in|out)\s+(" + _NAME + r")\s*:")
_INT_RE = re.compile(r"-?(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|\d[\d_]*)")


class UnsupportedOpError(Exception):
    """Op outside the allow-list, or an input the mapping cannot express."""


def _unquote(text) -> str:
    text = "" if text is None else str(text)
    if len(text) >= 2 and text[0] == text[-1] == '"':
        return text[1:-1]
    return text


def _int(value):
    """Integer from an attr value or an assembly token; None when absent."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        m = _INT_RE.search(value)
        if m:
            digits = m.group(0).replace("_", "")
            sign = -1 if digits.startswith("-") else 1
            body = digits.lstrip("-")
            base = {"0x": 16, "0b": 2, "0o": 8}.get(body[:2].lower(), 10)
            return sign * int(body, base)
    return None


def _attr(op: Op, *names):
    for name in names:
        if name in op.attrs:
            return op.attrs[name]
    return None


def _bracket(op: Op) -> str:
    m = _BRACKET_RE.search(op.text or "")
    return m.group(1) if m else ""


def _prim(name: str):
    """Handler for one primop: operands become args, inline numbers consts."""

    def handler(b: _Builder, op: Op, body: list) -> None:
        b.env[op.results[0]] = Expr(kind="prim", op=name,
                                    args=b.operands(op), consts=b.consts(op))

    handler.__name__ = "_h_" + name
    return handler


class _Builder:
    def __init__(self, decl: CircuitDecl):
        self.decl = decl
        self.source = decl.source or "<firrtl>"
        self.modules = {m.name: m for m in decl.modules}
        self.env = {}
        self.mem_names = {}
        self.port_of = {}

    # ---- circuit / module ------------------------------------------------
    def build(self) -> Circuit:
        circuit = Circuit(name=self.decl.name)
        for decl in self.decl.modules:
            circuit.modules[decl.name] = self.module(decl)
        return circuit

    def module(self, decl) -> Module:
        self.env = {p.name: Expr(kind="ref", name=p.name) for p in decl.ports}
        body = self.block(decl.ops)
        return Module(
            name=decl.name,
            ports=[Port(direction=_DIRECTIONS.get(p.direction, p.direction),
                        name=p.name, type=self.firtype(p.type),
                        loc=self.loc(decl.line)) for p in decl.ports],
            body=body,
            loc=self.loc(decl.line),
            ext=bool(getattr(decl, "ext", False)),
            defname=_unquote(getattr(decl, "defname", "") or ""),
            params=dict(getattr(decl, "params", {}) or {}),
        )

    def block(self, ops) -> list:
        body: list = []
        for op in ops:
            handler = _HANDLERS.get(op.name)
            if handler is None:
                raise self.unsupported(op)
            handler(self, op, body)
        return body

    # ---- helpers ---------------------------------------------------------
    def loc(self, line: int) -> str:
        return f"{self.source}:{line}" if line else self.source

    def unsupported(self, op: Op) -> UnsupportedOpError:
        text = " ".join((op.text or "").split())
        if len(text) > 80:
            text = text[:77] + "..."
        return UnsupportedOpError(
            f"{self.loc(op.line)}: unsupported op {op.name!r}: {text}")

    def value(self, op: Op, name: str) -> Expr:
        found = self.env.get(name)
        if found is None:
            raise UnsupportedOpError(
                f"{self.loc(op.line)}: {op.name}: unknown value %{name}")
        return found

    def operands(self, op: Op) -> list:
        return [self.value(op, name) for name in op.operands]

    def consts(self, op: Op) -> list:
        """Inline integer arguments (bits hi/lo, head/tail/pad amount)."""
        raw = _attr(op, "consts")
        if isinstance(raw, (list, tuple)):
            return [v for v in (_int(x) for x in raw) if v is not None]
        if op.name == "firrtl.bits":
            hi, lo = _int(_attr(op, "hi")), _int(_attr(op, "lo"))
            if hi is not None and lo is not None:
                return [hi, lo]
            m = _BITS_RE.search(op.text or "")
            return [int(m.group(1)), int(m.group(2))] if m else []
        amount = _int(_attr(op, "amount", "n"))
        if amount is not None:
            return [amount]
        m = _AMOUNT_RE.search(op.text or "")
        return [int(m.group(1))] if m else []

    def decl_name(self, op: Op) -> str:
        """Name of a wire/reg/node: interesting_name attr, else the SSA name."""
        name = _attr(op, "name", "interesting_name")
        if isinstance(name, str) and name and not name.startswith("#"):
            return _unquote(name.lstrip("@"))
        return op.results[0] if op.results else ""

    def firtype(self, t) -> FirType:
        if t is None:
            return FirType(kind="uint", width=-1)
        kind = t.kind[len("const."):] if t.kind.startswith("const.") else t.kind
        if kind == "bundle":
            return FirType(kind="bundle",
                           fields=[(n, bool(flip), self.firtype(ft))
                                   for n, flip, ft in t.fields])
        if kind == "vector":
            return FirType(kind="vector", elem=self.firtype(t.elem), size=t.size)
        if kind in ("clock", "reset", "asyncreset"):
            return FirType(kind=kind, width=1)
        return FirType(kind=kind, width=t.width)

    # ---- instances -------------------------------------------------------
    def inst_name(self, op: Op) -> str:
        for key in ("name", "instance"):
            name = _attr(op, key)
            if isinstance(name, str) and name:
                return _unquote(name.lstrip("@"))
        m = _INST_RE.search(op.text or "")
        if m:
            return _unquote(m.group(1))
        return op.results[0] if op.results else ""

    def inst_module(self, op: Op) -> str:
        for key in ("moduleName", "module", "sym"):
            name = _attr(op, key)
            if isinstance(name, str) and name:
                return _unquote(name.lstrip("@"))
        m = _SYMBOL_RE.search(op.text or "")
        return _unquote(m.group(1)) if m else ""

    def inst_ports(self, op: Op) -> list:
        """Instance port names, in result order."""
        decl = self.modules.get(self.inst_module(op))
        names = [p.name for p in decl.ports] if decl is not None else []
        if len(names) == len(op.results):
            return names
        m = re.search(r"@\S+\s*\((.*)\)\s*$", op.text or "")
        names = _IPORT_RE.findall(m.group(1)) if m else []
        return [_unquote(n) for n in names] if len(names) == len(op.results) else []


# ---- statement handlers --------------------------------------------------
def _h_wire(b: _Builder, op: Op, body: list) -> None:
    name = b.decl_name(op)
    body.append(Wire(name=name, type=b.firtype(op.type), loc=b.loc(op.line)))
    if op.results:
        b.env[op.results[0]] = Expr(kind="ref", name=name)


def _h_reg(b: _Builder, op: Op, body: list) -> None:
    name = b.decl_name(op)
    clock = b.operands(op)[0]
    body.append(Reg(name=name, type=b.firtype(op.type), clock=clock,
                    loc=b.loc(op.line)))
    if op.results:
        b.env[op.results[0]] = Expr(kind="ref", name=name)


def _h_regreset(b: _Builder, op: Op, body: list) -> None:
    name = b.decl_name(op)
    clock, reset, init = b.operands(op)[:3]
    body.append(Reg(name=name, type=b.firtype(op.type), clock=clock,
                    reset=reset, init=init, loc=b.loc(op.line)))
    if op.results:
        b.env[op.results[0]] = Expr(kind="ref", name=name)


def _h_node(b: _Builder, op: Op, body: list) -> None:
    name = b.decl_name(op)
    body.append(Node(name=name, expr=b.operands(op)[0], loc=b.loc(op.line)))
    if op.results:
        b.env[op.results[0]] = Expr(kind="ref", name=name)


def _h_connect(b: _Builder, op: Op, body: list) -> None:
    lhs, rhs = b.operands(op)[:2]
    if rhs.kind == "invalid":
        body.append(Invalidate(expr=lhs, loc=b.loc(op.line)))
    else:
        body.append(Connect(lhs=lhs, rhs=rhs, loc=b.loc(op.line)))


def _h_when(b: _Builder, op: Op, body: list) -> None:
    cond = b.operands(op)[0]
    then = b.block(op.regions[0]) if op.regions else []
    els = b.block(op.regions[1]) if len(op.regions) > 1 and op.regions[1] else None
    body.append(When(cond=cond, then=then, els=els, loc=b.loc(op.line)))


def _h_skip(b: _Builder, op: Op, body: list) -> None:
    body.append(Skip(loc=b.loc(op.line)))


def _h_drop(b: _Builder, op: Op, body: list) -> None:
    """printf/assert: simulation side effects with no hardware meaning."""


def _h_instance(b: _Builder, op: Op, body: list) -> None:
    name = b.inst_name(op)
    body.append(Inst(name=name, module=b.inst_module(op), loc=b.loc(op.line)))
    base = Expr(kind="ref", name=name)
    ports = b.inst_ports(op)
    if ports:
        for ssa, port in zip(op.results, ports):
            b.env[ssa] = Expr(kind="subfield", base=base, name=port)
    elif len(op.results) == 1:
        b.env[op.results[0]] = base
    elif op.results:
        raise UnsupportedOpError(
            f"{b.loc(op.line)}: firrtl.instance {name}: cannot map "
            f"{len(op.results)} results to ports")


# ---- value handlers ------------------------------------------------------
def _h_constant(b: _Builder, op: Op, body: list) -> None:
    value = _int(_attr(op, "value"))
    if value is None:
        m = _CONST_RE.search(op.text or "")
        value = int(m.group(1)) if m else 0
    t = b.firtype(op.type)
    b.env[op.results[0]] = Expr(kind="lit", value=value,
                                width=max(t.width, 0), signed=t.kind == "sint")


def _h_constcast(b: _Builder, op: Op, body: list) -> None:
    b.env[op.results[0]] = b.value(op, op.operands[0])


def _field_name(b: _Builder, op: Op) -> str:
    """Field name of a bundle operand: explicit attr, else the operand type."""
    name = _attr(op, "field", "name")
    if isinstance(name, str) and name:
        return _unquote(name)
    index = _attr(op, "fieldIndex")
    if isinstance(index, int) and op.operand_types:
        fields = getattr(op.operand_types[0], "fields", None) or []
        if index < len(fields):
            return fields[index][0]
    raise UnsupportedOpError(f"{b.loc(op.line)}: {op.name}: cannot resolve field")


_MEM_KIND = {"chirrtl.combmem": "cmem", "chirrtl.seqmem": "smem"}
_MEM_DIR = {0: "infer", 1: "read", 2: "write", 3: "readwrite"}


def _h_mem(b: _Builder, op: Op, body: list) -> None:
    name = _unquote(_attr(op, "name") or (op.results[0] if op.results else ""))
    t = op.type
    if t is None or t.kind != "cmemory":
        raise UnsupportedOpError(f"{b.loc(op.line)}: {op.name}: missing memory type")
    body.append(MemDecl(name=name, kind=_MEM_KIND[op.name],
                        type=b.firtype(t.elem), depth=t.size,
                        loc=b.loc(op.line)))
    b.mem_names[op.results[0]] = name


def _h_memoryport(b: _Builder, op: Op, body: list) -> None:
    mem = b.mem_names.get(op.operands[0])
    if mem is None or len(op.results) < 2:
        raise UnsupportedOpError(f"{b.loc(op.line)}: {op.name}: unknown memory")
    port = _unquote(_attr(op, "name") or "")
    b.port_of[op.results[1]] = (mem, port, _MEM_DIR.get(_attr(op, "direction"), "infer"))
    b.env[op.results[0]] = Expr(kind="ref", name=port)


def _h_memoryaccess(b: _Builder, op: Op, body: list) -> None:
    found = b.port_of.get(op.operands[0])
    if found is None or len(op.operands) < 3:
        raise UnsupportedOpError(f"{b.loc(op.line)}: {op.name}: unknown memory port")
    mem, port, kind = found
    body.append(MemPort(portkind=kind, name=port, mem=mem,
                        index=b.value(op, op.operands[1]),
                        clock=b.value(op, op.operands[2]), loc=b.loc(op.line)))


def _h_cast(b: _Builder, op: Op, body: list) -> None:
    b.env[op.results[0]] = b.value(op, op.operands[0])


def _h_as(b: _Builder, op: Op, body: list) -> None:
    """Signedness or clock conversion keeps its primop so widths stay exact."""
    b.env[op.results[0]] = Expr(kind="prim", op=op.name.split(".")[1],
                                args=b.operands(op))


def _h_subfield(b: _Builder, op: Op, body: list) -> None:
    base = b.value(op, op.operands[0])
    if base.kind == "invalid":
        b.env[op.results[0]] = base
        return
    b.env[op.results[0]] = Expr(kind="subfield", base=base, name=_field_name(b, op))


def _h_subindex(b: _Builder, op: Op, body: list) -> None:
    base = b.value(op, op.operands[0])
    idx = _int(_attr(op, "index", "idx", "fieldIndex"))
    if idx is None:
        idx = _int(_bracket(op))
    if base.kind == "invalid":
        b.env[op.results[0]] = base
        return
    b.env[op.results[0]] = Expr(kind="subindex", base=base, idx=idx or 0)


def _const_index(op: Op, index: Expr):
    """The static position of a literal sub-access index, else None.

    FIRRTL 1.x (Chisel 3.5) spells a constant vector index as a sub-access,
    `v[UInt<1>("h0")]`, where FIRRTL 2+ writes the static `v[0]`.  The lowering
    expects every dynamic index to precede the static links of an access chain
    (`dyn_links` / `rest_static` in `_lhs_leaf_list`), so a constant sub-access
    in front of `[k].field[idx]` is rejected with "bad index".  Treating the
    literal as a static index gives both spellings the same shape.

    An index past the end of the vector keeps its dynamic meaning (never
    selects an element) and is left as a sub-access.
    """
    if index.kind != "lit" or index.signed:
        return None
    base_t = op.operand_types[0] if op.operand_types else None
    size = getattr(base_t, "size", -1)
    if getattr(base_t, "kind", "") == "vector" and 0 <= index.value < size:
        return index.value
    return None


def _h_subaccess(b: _Builder, op: Op, body: list) -> None:
    base = b.value(op, op.operands[0])
    if len(op.operands) > 1:
        index = b.value(op, op.operands[1])
    else:
        index = Expr(kind="ref", name=_unquote(_bracket(op).lstrip("%")))
    if base.kind == "invalid":
        b.env[op.results[0]] = base
        return
    static = _const_index(op, index)
    if static is not None:
        b.env[op.results[0]] = Expr(kind="subindex", base=base, idx=static)
        return
    b.env[op.results[0]] = Expr(kind="subaccess", base=base, index=index)


def _h_invalidvalue(b: _Builder, op: Op, body: list) -> None:
    b.env[op.results[0]] = Expr(kind="invalid", width=1)


_PRIMOPS = (
    "add", "sub", "mul", "div", "rem", "and", "or", "xor", "not", "eq", "neq",
    "lt", "leq", "gt", "geq", "pad", "asUInt", "asSInt", "asClock",
    "asAsyncReset", "shl", "shr", "dshl", "dshr", "cvt", "neg", "bits", "head",
    "tail", "cat", "mux", "andr", "orr", "xorr", "validif",
)

# One entry per supported op; module headers live in ModuleDecl, not here.
_HANDLERS = {
    "firrtl.wire": _h_wire,
    "firrtl.reg": _h_reg,
    "firrtl.regreset": _h_regreset,
    "firrtl.node": _h_node,
    "firrtl.connect": _h_connect,
    "firrtl.strictconnect": _h_connect,
    "firrtl.when": _h_when,
    "firrtl.skip": _h_skip,
    "firrtl.printf": _h_drop,
    "firrtl.assert": _h_drop,
    "firrtl.instance": _h_instance,
    "firrtl.constant": _h_constant,
    "firrtl.const": _h_constant,
    "firrtl.constCast": _h_constcast,
    "firrtl.resetCast": _h_cast,
    "firrtl.asUInt": _h_as,
    "firrtl.asSInt": _h_as,
    "firrtl.asClock": _h_as,
    "firrtl.asAsyncReset": _h_as,
    "chirrtl.combmem": _h_mem,
    "chirrtl.seqmem": _h_mem,
    "chirrtl.memoryport": _h_memoryport,
    "chirrtl.memoryport.access": _h_memoryaccess,
    "firrtl.subfield": _h_subfield,
    "firrtl.subindex": _h_subindex,
    "firrtl.subaccess": _h_subaccess,
    "firrtl.invalidvalue": _h_invalidvalue,
}
_HANDLERS.update({f"firrtl.{name}": _prim(name) for name in _PRIMOPS})


def to_circuit(decl: CircuitDecl) -> Circuit:
    """Rebuild the textual front end's AST from a dialect-level circuit."""
    return _Builder(decl).build()