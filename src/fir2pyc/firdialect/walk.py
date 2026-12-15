"""Walk the generic FIRRTL dialect with the CIRCT bindings into :mod:`.ir`."""

import re

from .ir import CircuitDecl, FirType, ModuleDecl, Op, PortDecl




class WalkError(Exception):
    def __init__(self, source: str, message: str) -> None:
        super().__init__(f"{source}: {message}")
        self.source = source
        self.message = message


def read_generic_file(path: str) -> CircuitDecl:
    with open(path, encoding="utf-8") as f:
        return read_generic_text(f.read(), source=path)


def read_generic_text(text: str, source: str = "<mlir>") -> CircuitDecl:
    try:
        from circt.ir import Context, Module
    except ImportError as exc:
        raise WalkError(source, "requires the circt bindings: pip install circt==1.62.0") from exc

    ctx = Context()
    ctx.allow_unregistered_dialects = True
    with ctx:
        module = Module.parse(text)
        circuits = [op for op in module.body.operations
                    if op.operation.name == "firrtl.circuit"]
        if len(circuits) != 1:
            raise WalkError(source, f"expected one firrtl.circuit, got {len(circuits)}")
        circuit = circuits[0]
        decl = CircuitDecl(name=_string(_attr(circuit, "name")), source=source)
        block = circuit.regions[0].blocks[0]
        for op in block.operations:
            kind = op.operation.name
            if kind not in ("firrtl.module", "firrtl.extmodule"):
                raise WalkError(source, f"unexpected top-level op {kind!r}")
            decl.modules.append(_module(op, source))
        return decl


def _module(op, source: str) -> ModuleDecl:
    operation = op.operation
    sym = _attr(op, "sym_name")
    name = getattr(sym, "value", str(sym))
    private = str(_attr(op, "sym_visibility") or "") == "private"
    if operation.name == "firrtl.extmodule":
        decl = ModuleDecl(name=name, ports=_declared_ports(operation, source),
                          private=private, line=_line(operation), ext=True)
        decl.defname = str(_attr(op, "defname") or "")
        decl.params = _parameters(operation)
        return decl
    block = operation.regions[0].blocks[0]
    ports = _ports(operation, block, source)
    decl = ModuleDecl(name=name, ports=ports, private=private,
                      line=_line(operation))
    names = {}
    for i, arg in enumerate(block.arguments):
        names[arg] = ports[i].name if i < len(ports) else f"arg{i}"
    _walk_block(block, names, decl.ops, source, [0])
    return decl


def _ports(operation, block, source: str) -> list:
    names = _attr(operation, "portNames")
    names = [str(getattr(n, "value", n)) for n in names] if names is not None else []
    dirs = _attr(operation, "portDirections")
    mask = getattr(dirs, "value", 0) or 0
    count = len(block.arguments)
    if names and len(names) != count:
        raise WalkError(source, f"portNames {len(names)} != {count} block args")
    ports = []
    for i, arg in enumerate(block.arguments):
        out = (mask >> i) & 1
        ports.append(PortDecl(direction="out" if out else "in",
                              name=names[i] if names else f"arg{i}",
                              type=parse_type(str(arg.type), source)))
    return ports


_PARAM_RE = re.compile(r'#firrtl\.param\.decl<"([^"]+)": [^=]+= (.*)>')


def _parameters(operation) -> dict:
    """Extmodule parameters as printed by the dialect, name to raw value."""
    raw = _attr(operation, "parameters")
    params = {}
    for item in (raw or []):
        match = _PARAM_RE.match(str(item))
        if match:
            params[match.group(1)] = match.group(2).strip()
    return params


def _declared_ports(operation, source: str) -> list:
    """Ports of an extmodule: declared by attributes, not by block arguments."""
    names = _attr(operation, "portNames")
    types = _attr(operation, "portTypes")
    dirs = getattr(_attr(operation, "portDirections"), "value", 0) or 0
    names = [str(getattr(n, "value", n)) for n in names] if names is not None else []
    types = list(types) if types is not None else []
    if len(names) != len(types):
        raise WalkError(source, f"extmodule {len(names)} names vs {len(types)} types")
    return [PortDecl(direction="out" if (dirs >> i) & 1 else "in",
                     name=names[i], type=parse_type(str(types[i]), source))
            for i in range(len(names))]


def _walk_block(block, names: dict, out: list, source: str, counter: list) -> None:
    for op in block.operations:
        operation = op.operation
        counter[0] += 1
        results = [f"v{counter[0]}" if len(operation.results) == 1
                   else f"v{counter[0]}#{i}" for i in range(len(operation.results))]
        operands = [_operand(v, names, source) for v in operation.operands]
        operand_types = [parse_type(str(v.type), source) for v in operation.operands]
        regions = []
        for region in operation.regions:
            inner = []
            for inner_block in region.blocks:
                _walk_block(inner_block, names, inner, source, counter)
            regions.append(inner)
        line = _line(operation)
        out.append(Op(name=operation.name, results=results, operands=operands,
                      operand_types=operand_types,
                      type=_result_type(operation, source),
                      attrs=_attrs(operation), regions=regions,
                      line=line, text=f"{operation.name} @{line}"))
        for name, value in zip(results, operation.results):
            names[value] = name


def _line(operation) -> int:
    match = re.search(r":(\d+):(\d+)", str(operation.location))
    return int(match.group(1)) if match else 0


def _operand(value, names: dict, source: str) -> str:
    found = names.get(value)
    if found is None:
        raise WalkError(source, "operand without a definition")
    return found


def _result_type(operation, source: str):
    if len(operation.results) != 1:
        return None
    return parse_type(str(operation.results[0].type), source)


def _string(attr) -> str:
    """Plain text of a string attribute, without the printed quotes."""
    if attr is None:
        return ""
    value = getattr(attr, "value", None)
    return str(value) if value is not None else str(attr).strip('"')


_ATTR_INT_RE = re.compile(r"^(?:(\d+)')?(?:([hbod])([0-9a-fA-F]+)|(\d+))$")


def _int_attr(attr) -> int:
    """Exact integer of an attribute; IntegerAttr.value wraps past 64 bits."""
    text = str(attr).split(" : ", 1)[0].strip()
    sign = -1 if text.startswith("-") else 1
    match = _ATTR_INT_RE.match(text.lstrip("-"))
    if not match:
        raise WalkError("<attribute>", f"unparsable integer attribute {text!r}")
    radix, digits, decimal = match.groups()[1:]
    if decimal is not None:
        return sign * int(decimal)
    return sign * int(digits, {"h": 16, "b": 2, "o": 8, "d": 10}[radix])


def _attrs(operation) -> dict:
    out = {}
    for named in operation.attributes:
        attr = named.attr
        value = getattr(attr, "value", None)
        if isinstance(value, int) and not isinstance(value, bool):
            value = _int_attr(attr)
        elif value is None:
            if hasattr(attr, "__iter__"):
                value = [str(getattr(e, "value", e)) for e in attr]
            else:
                value = str(attr)
        out[named.name] = value
    return out


def _attr(operation, name: str):
    for named in operation.attributes:
        if named.name == name:
            return named.attr
    return None


_KINDS = {"uint": "uint", "sint": "sint", "clock": "clock", "reset": "reset",
          "asyncreset": "asyncreset", "cmemoryport": "cmemoryport"}


def parse_type(text: str, source: str = "<mlir>") -> FirType:
    kind, rest = _parse(text.strip(), source)
    if rest:
        raise WalkError(source, f"trailing type text {rest!r}")
    return kind


def _parse(text: str, source: str):
    for prefix in ("!firrtl.", "!chirrtl."):
        if text.startswith(prefix):
            text = text[len(prefix):]
            break
    if text.startswith("const."):
        return _parse(text[len("const."):], source)
    for name in ("asyncreset", "cmemoryport", "clock", "reset", "sint", "uint"):
        if text.startswith(name):
            rest = text[len(name):]
            if rest.startswith("<") and name in ("uint", "sint"):
                width, rest = _int_angle(rest, source)
                return FirType(kind=name, width=width), rest
            return FirType(kind=_KINDS[name]), rest
    if text.startswith("const.uint"):
        width, rest = _int_angle(text[len("const.uint"):], source)
        return FirType(kind="uint", width=width), rest
    if text.startswith("bundle<"):
        return _bundle(text[len("bundle<"):], source)
    if text.startswith("vector<"):
        elem, rest = _parse(text[len("vector<"):], source)
        if not rest.startswith(","):
            raise WalkError(source, f"bad vector type {text[:40]!r}")
        size, rest = _int_angle(rest, source, opener=",")
        return FirType(kind="vector", elem=elem, size=size), rest
    if text.startswith("cmemory<"):
        elem, rest = _parse(text[len("cmemory<"):], source)
        if not rest.startswith(","):
            raise WalkError(source, f"bad cmemory type {text[:40]!r}")
        size, rest = _int_angle(rest, source, opener=",")
        return FirType(kind="cmemory", elem=elem, size=size), rest
    raise WalkError(source, f"unknown type {text[:40]!r}")


def _int_angle(text: str, source: str, opener: str = "<"):
    if not text.startswith(opener):
        raise WalkError(source, f"expected {opener!r} in type {text[:40]!r}")
    end = text.find(">")
    if end < 0:
        raise WalkError(source, f"unterminated type {text[:40]!r}")
    digits = text[1:end].strip()
    if not digits.isdigit():
        raise WalkError(source, f"bad width {digits!r}")
    return int(digits), text[end + 1:]


def _bundle(text: str, source: str):
    fields = []
    rest = text
    while True:
        rest = rest.lstrip(", ")
        if rest.startswith(">"):
            return FirType(kind="bundle", fields=fields), rest[1:]
        match = re.match(r'("([^"]*)"|[A-Za-z_$][\w$]*|\d+)( flip)?: ', rest)
        if not match:
            raise WalkError(source, f"bad bundle field in {text[:40]!r}")
        name = match.group(2) if match.group(2) is not None else match.group(1)
        field_type, rest = _parse(rest[match.end():], source)
        fields.append((name, bool(match.group(3)), field_type))