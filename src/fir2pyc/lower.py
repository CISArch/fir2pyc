"""FIRRTL AST -> pyc textual MLIR lowering.

Strategy per module (mirrors firtool's LowerToLowFIRRTL in spirit, x-initial-0
convention of verilog2pyc):

  1. Flatten every aggregate (bundles/vectors incl. flip) into scalar leaves.
     UInt<w>/SInt<w> -> i<w> (SInt signedness carried per-leaf, expressed via
     op choice: slt/ult, sdiv/udiv, sext/zext, ashr/lshr).  Clock/Reset/
     AsyncReset leaves -> !pyc.clock / !pyc.reset and are NEVER pyc.wire's
     (pyc wire types are integer-only); their values resolve to the module's
     primary clock/reset argument through driver-chain tracing, with
     approximation counted whenever the chain is not a clean passthrough.
  2. Walk statements with a condition stack collecting per-leaf driver lists
     (last-connect-wins).  `invalidate` lowers to connect-to-zero, which is
     equivalent under the x-0 convention firtool also uses.
  3. Emit structurally: constants (hoisted to block top) -> wires -> memory
     banks -> regs (wire+assign cut for next) -> instances (program order) ->
     assigns -> return.  Everything else (node prims, mux folds, read muxes)
     is emitted lazily bottom-up with memoization, which guarantees SSA
     dominance by construction.
  4. Memories (cmem/smem) lower to scalar register banks with mux-tree reads;
     `read` ports register their address first (read latency 1) and register
     their enable too, so the data is 0 in the cycles that follow a disabled
     read -- firtool's  RW0_rdata = ren_d & ~rmode_d ? Memory[raddr_d] : 'x
     under the x-0 convention (a held address would replay the last addressed
     entry instead); `infer`
     (cmem) ports read pre-edge data combinationally.  A mem write port's
     enable is its declaration condition; multiple write ports fold in
     declaration order (later wins on simultaneous hits).
  5. extmodule instances: outputs tied to their DEFAULT parameter (the
     plusarg_reader stub semantics of the verilog flow).
  6. v2p reset tie-off convention: every func gets a trailing %pyc_rst
     !pyc.reset argument (reads as 0 when undriven).

Approximations (each counted via note() and reported):
  - bare `reg` (no reset): init follows next (unconditional loads) or
    `en ? next : q` when the register reads reset as data, so it never
    resets whatever the trailing %pyc_rst carries; other conditional bare
    regs keep init 0 (power-up 0; a write landing during pyc_rst is lost).
    A bare reg whose every driver feeds literal 0 (or that has no driver at
    all) is constant 0 under the x-0 convention and is folded away at emission
    (`fold_dead_reg` stat) -- the same fold firtool makes; otherwise the
    netlist keeps a flop with neither a reset nor a defined power-up value.
    The same fold runs once more after the next/enable expressions have been
    resolved, so a bare reg whose next value or enable *folds* to constant 0
    (nodes, refs to folded regs, constant conditions) goes too.
  - regreset whose reset expression is not the primary reset port.
  - reg whose clock expression is not the primary clock port reference.
  - asClock/asAsyncReset-from-data and non-passthrough clockish wires.

Emission contract: fir2pyc/docs/pyc_emit_contract.md (pyCircuit-dev, pyc4.0).
"""

from __future__ import annotations

import copy
import re
from collections import OrderedDict

from .ast import (
    Circuit, Connect, Expr, FirType, Inst, Invalidate, MemDecl, MemPort,
    Module, Node, Port, Reg, Skip, When, Wire,
)


class LowerError(Exception):
    """Lowering failure with a precise cause; never silently degraded."""


MAX_WIDTH = 16384         # sanity cap (dshl widths can legitimately exceed 4k)
ORPHAN_FB = False         # module-level orphan width fallback flag
MAX_BANK_DEPTH = 64       # register-bank memory limit; beyond -> real byte_mem


class _RealMemCycle(Exception):
    """Combinational read->write dependency through one memory field.

    No longer raised for async_mem_nm: a read only reserves a `pyc.wire` and
    the op is emitted after the body, so a read that feeds a write of the
    same memory resolves to plain read -> logic -> write port.  Kept as the
    signal `_real_mem_write_ops` raises if lowering a write operand ever
    re-enters the field, so such a case still degrades instead of looping."""
ZERO_METRICS = ('{"ast_node_count":0,"collection_count":0,'
                '"collection_instance_count":0,"estimated_inline_cost":0,'
                '"hardware_call_count":0,"instance_count":0,"loop_count":0,'
                '"module_call_count":0,"module_family_collection_count":0,'
                '"repeat_pressure":0,"repeated_body_clusters":[],"source_loc":0,'
                '"state_alloc_count":0,"state_call_count":0}')


# ---------------------------------------------------------------------------
# Leaves
# ---------------------------------------------------------------------------

class Leaf:
    """A scalar signal leaf after aggregate flattening."""

    __slots__ = ("root", "path", "kind", "_w", "leaf_id", "drivers",
                 "is_input", "is_zw")

    @property
    def width(self):
        return self._w

    @width.setter
    def width(self, v):
        # orphan fallback: unresolved bare scalars coerce to 1 at any stage
        if v is not None and v < 0 and ORPHAN_FB:
            v = 1
        self._w = v

    def __init__(self, root: str, path: str, ftype: FirType, leaf_id):
        self.root = root
        self.path = path            # "" or ".a.b" / "[2]" suffix from root
        self.kind = ftype.kind      # uint|sint|clock|reset|asyncreset|analog|probe
        self.width = getattr(ftype, "width", 1)
        self.is_zw = (self.kind in ("uint", "sint") and self.width == 0)
        self.leaf_id = leaf_id
        self.drivers = []           # [(cond_expr_or_None, value_expr_or_None)]
        self.is_input = False

    @property
    def is_clockish(self) -> bool:
        return self.kind in ("clock", "reset", "asyncreset")

    def key(self) -> str:
        return self.root + self.path

    def pyctype(self) -> str:
        if self.kind == "clock":
            return "!pyc.clock"
        if self.kind in ("reset", "asyncreset"):
            return "!pyc.reset"
        if self.kind in ("uint", "sint"):
            if self.width < 1:
                if ORPHAN_FB:
                    self.width = 1
                    self.is_zw = False
                else:
                    raise LowerError(
                        f"leaf {self.full()} has unresolved width (bare "
                        f"UInt/SInt with no inferable width); cannot emit")
            return f"i{self.width}"
        raise LowerError(f"leaf {self.full()} has non-emittable type {self.kind}")

    def signed(self) -> bool:
        return self.kind == "sint"

    def full(self) -> str:
        return f"{self.root}{self.path}"


def _name_join(segs):
    """Join path segments: identifiers joined by '.', array indexes attach
    directly to the preceding segment ('group[0]')."""
    out = []
    for seg in segs:
        if re.match(r"^\[\d+\]$", seg):
            if out:
                out[-1] = out[-1] + seg
            else:
                out.append(seg)
        else:
            out.append(seg)
    return out


def _split_first_seg(path: str):
    """Split leading port-name segment: '.io.enq' -> ('io', '.enq')."""
    if not path:
        return "", ""
    segs = _path_segments(path)
    if not segs:
        return "", ""
    first = segs[0]
    port_name = first[1:] if first.startswith(".") else first
    return port_name, "".join(segs[1:])


def _strip_first_seg(path: str) -> str:
    """Drop the leading port-name segment: '.io.enq' -> '.enq'."""
    return _split_first_seg(path)[1]


def _path_segments(path: str) -> list:
    if not path:
        return []
    return re.findall(r"\.[^.\[\]]+|\[\d+\]", path)


def idx_width(n: int) -> int:
    return max(1, (max(n - 1, 0)).bit_length())


def reset_port_name(mod: Module) -> "str | None":
    """Name of the module's primary reset port (first scalar reset/asyncreset
    input), or None when the module has no reset-typed port."""
    for p in mod.ports:
        if p.direction == "input" and p.type.kind in ("reset", "asyncreset"):
            return p.name
    return None


def decl_t(decl, env) -> FirType:
    """Port bundle of an instance declaration (parent view)."""
    sub = env.circuit.modules[decl.module]
    return env.port_bundle_of(sub)


# ---------------------------------------------------------------------------
# Expression typing (FIRRTL width rules)
# ---------------------------------------------------------------------------

def expr_type(e: Expr, env) -> FirType:
    k = e.kind
    if k == "lit":
        return FirType(kind="sint" if e.signed else "uint", width=e.width)
    if k == "ref":
        return env.ref_type(e.name)
    if k == "subfield":
        t = expr_type(e.base, env)
        if t is None:
            raise LowerError(f"subfield on unresolved type")
        if t.kind != "bundle":
            raise LowerError(f"subfield .{e.name} on non-bundle {t}")
        for name, _flip, ft in t.fields:
            if name == e.name:
                return ft
        raise LowerError(f"no field .{e.name} in bundle")
    if k == "subindex":
        t = expr_type(e.base, env)
        if t.kind != "vector":
            raise LowerError(f"subindex [{e.idx}] on non-vector {t}")
        if e.idx >= t.size:
            raise LowerError(f"subindex [{e.idx}] out of range {t.size}")
        return t.elem
    if k == "subaccess":
        t = expr_type(e.base, env)
        if t.kind != "vector":
            raise LowerError(f"subaccess on non-vector {t}")
        return t.elem
    if k == "prim":
        return _prim_type(e, env)
    raise LowerError(f"cannot type expression kind {k}")


def _prim_type(e: Expr, env) -> FirType:
    op = e.op
    if op in ("asClock", "asAsyncReset"):
        return FirType(kind="clock" if op == "asClock" else "asyncreset", width=1)
    if op == "asUInt":
        t = expr_type(e.args[0], env)
        if t is not None and t.kind in ("uint", "sint", "clock", "reset", "asyncreset"):
            return FirType(kind="uint", width=max(t.width, 1))
        raise LowerError(f"asUInt on {t}")
    if op == "asSInt":
        t = expr_type(e.args[0], env)
        if t.kind in ("uint", "sint"):
            return FirType(kind="sint", width=max(t.width, 1))
        raise LowerError(f"asSInt on {t}")
    if op == "mux":
        return _widen_type(expr_type(e.args[1], env), expr_type(e.args[2], env))
    if op in ("eq", "neq", "lt", "leq", "gt", "geq", "andr", "orr", "xorr"):
        return FirType(kind="uint", width=1)
    if op in ("add", "sub"):
        ta, tb = expr_type(e.args[0], env), expr_type(e.args[1], env)
        return FirType(kind=ta.kind, width=max(ta.width, tb.width) + 1)
    if op == "mul":
        ta, tb = expr_type(e.args[0], env), expr_type(e.args[1], env)
        return FirType(kind=ta.kind, width=ta.width + tb.width)
    if op == "div":
        t = expr_type(e.args[0], env)
        return FirType(kind=t.kind, width=t.width)
    if op == "rem":
        ta, tb = expr_type(e.args[0], env), expr_type(e.args[1], env)
        return FirType(kind=ta.kind, width=min(ta.width, tb.width))
    if op in ("and", "or", "xor"):
        ta, tb = expr_type(e.args[0], env), expr_type(e.args[1], env)
        return FirType(kind=ta.kind, width=max(ta.width, tb.width))
    if op == "not":
        t = expr_type(e.args[0], env)
        return FirType(kind=t.kind, width=t.width)
    if op == "neg":
        t = expr_type(e.args[0], env)
        return FirType(kind="sint" if t.kind == "sint" else "uint",
                       width=t.width + 1)
    if op == "pad":
        t = expr_type(e.args[0], env)
        return FirType(kind=t.kind, width=max(t.width, e.consts[0]))
    if op == "head":
        return FirType(kind=expr_type(e.args[0], env).kind, width=e.consts[0])
    if op == "tail":
        t = expr_type(e.args[0], env)
        if t.width < 0:
            return FirType(kind=t.kind, width=-1)  # unresolved bare operand
        return FirType(kind=t.kind, width=max(t.width - e.consts[0], 1))
    if op == "shl":
        t = expr_type(e.args[0], env)
        return FirType(kind=t.kind, width=t.width + e.consts[0])
    if op == "shr":
        t = expr_type(e.args[0], env)
        if t.width < 0:
            return FirType(kind=t.kind, width=-1)  # unresolved bare operand
        return FirType(kind=t.kind, width=max(t.width - e.consts[0], 1))
    if op == "dshl":
        ta, tb = expr_type(e.args[0], env), expr_type(e.args[1], env)
        bwidth = max(tb.width, 0)  # bare-UInt amount: clamp for width math
        return FirType(kind=ta.kind,
                       width=ta.width + (1 << min(bwidth, 12)) - 1)
    if op == "dshr":
        t = expr_type(e.args[0], env)
        return FirType(kind=t.kind, width=t.width)
    if op == "cvt":
        t = expr_type(e.args[0], env)
        return FirType(kind="sint", width=t.width + 1)
    if op == "bits":
        hi, lo = e.consts[0], e.consts[1]
        return FirType(kind="uint", width=hi - lo + 1)
    if op == "cat":
        wa = expr_type(e.args[0], env).width
        wb = expr_type(e.args[1], env).width
        return FirType(kind="uint", width=wa + wb)
    if op == "validif":
        return expr_type(e.args[1], env)
    raise LowerError(f"unknown primop {op!r}")


def _agg_total_width(t: FirType) -> int:
    if t.kind in ("bundle", "vector"):
        if t.kind == "bundle":
            return sum(_agg_total_width(ft) for _n, _fl, ft in t.fields)
        return t.size * _agg_total_width(t.elem)
    return getattr(t, "width", 1)


def _widen_type(a: FirType, b: FirType) -> FirType:
    if a.kind == "clock" or b.kind == "clock":
        if a.kind == b.kind:
            return a
        raise LowerError(f"mux of clockish arms {a} / {b}")
    if a.kind in ("reset", "asyncreset") or b.kind in ("reset", "asyncreset"):
        if a.kind == b.kind:
            return a
        if a.kind == "reset" and b.kind in ("uint", "asyncreset"):
            return b
        if b.kind == "reset" and a.kind in ("uint", "asyncreset"):
            return a
        return FirType(kind="uint", width=1)
    if a.kind in ("bundle", "vector") or b.kind in ("bundle", "vector"):
        if a.kind == "bundle" and b.kind == "bundle" and \
                [n for n, _f, _t in a.fields] == [n for n, _f, _t in b.fields]:
            return a
        if (a.kind == "vector" and b.kind == "vector"
                and a.size == b.size and a.elem.kind == b.elem.kind
                and a.elem.width == b.elem.width):
            return a
        return FirType(kind="uint",
                       width=max(_agg_total_width(a), _agg_total_width(b), 1))
    kind = "sint" if "sint" in (a.kind, b.kind) else "uint"
    return FirType(kind=kind, width=max(a.width, b.width))


# ---------------------------------------------------------------------------
# Env: declarations of one module
# ---------------------------------------------------------------------------

class Env:
    def __init__(self, mod: Module, circuit: Circuit):
        self.mod = mod
        self.circuit = circuit
        self.decls: "OrderedDict[str, object]" = OrderedDict()
        self.types: "OrderedDict[str, FirType | None]" = OrderedDict()
        for p in mod.ports:
            self.decls[p.name] = p
            self.types[p.name] = p.type
        self._walk(mod.body)

    def _walk(self, stmts) -> None:
        for s in stmts:
            if isinstance(s, (Wire, Reg)):
                self.decls[s.name] = s
                self.types[s.name] = s.type
            elif isinstance(s, Node):
                self.decls[s.name] = s
                try:
                    self.types[s.name] = expr_type(s.expr, self)
                except LowerError:
                    self.types[s.name] = None
            elif isinstance(s, Inst):
                self.decls[s.name] = s
                sub = self.circuit.modules.get(s.module)
                if sub is None:
                    raise LowerError(f"inst {s.name}: unknown module {s.module}")
                self.types[s.name] = self.port_bundle_of(sub)
            elif isinstance(s, MemDecl):
                self.decls[s.name] = s
                self.types[s.name] = None
            elif isinstance(s, MemPort):
                self.decls[s.name] = s
                mem = self.decls.get(s.mem)
                self.types[s.name] = mem.type if isinstance(mem, MemDecl) else None
            elif isinstance(s, When):
                self._walk(s.then)
                if s.els:
                    self._walk(s.els)

    def port_bundle_of(self, mod: Module) -> FirType:
        fields = [(p.name, p.direction == "input", p.type) for p in mod.ports]
        return FirType(kind="bundle", fields=fields)

    def ref_type(self, name: str) -> FirType:
        if name not in self.types:
            raise LowerError(f"reference to undeclared {name!r}")
        t = self.types[name]
        if t is None:
            raise LowerError(f"type of {name!r} not resolved")
        return t


# ---------------------------------------------------------------------------
# Module lowering
# ---------------------------------------------------------------------------

def compile_probe_names(pattern: str):
    """Compile the --probe-names regex; an empty pattern disables naming."""
    return re.compile(pattern) if pattern else None


def probe_field_name(module: str, leaf_path: str) -> str:
    """Probe field name '<Module>.<leaf-path>' with exactly one separator dot."""
    path = leaf_path.lstrip(".")
    return f"{module}.{path}" if path else module


def _mlir_string(text: str) -> str:
    """Quote text as an MLIR string literal."""
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


class ModuleLower:
    def __init__(self, circuit: Circuit, mod: Module, symbol: str,
                 note=lambda kind, detail: None,
                 stub_oversized_mems: bool = False,
                 mem_reg_bank_cap: int = MAX_BANK_DEPTH,
                 probe_names: str = "",
                 stub_extmodules: bool = False,
                 keep_extmodules: tuple = ()):
        self.stub_extmodules = stub_extmodules
        self.keep_ext = frozenset(keep_extmodules)
        self.probe_re = compile_probe_names(probe_names)
        self.stub_oversized_mems = stub_oversized_mems
        self.mem_reg_bank_cap = mem_reg_bank_cap
        # (mem_name, field, reason) for every field/memory that was degraded
        # to a stub; lower_circuit turns these into an error unless allowed.
        self.stub_details: list = []
        self._mem_op_seq = 0
        self._fb_on = False
        self.circuit = circuit
        self.mod = mod
        self.symbol = symbol
        self.note = note
        self.env = Env(mod, circuit)
        self.leaves: "OrderedDict[str, Leaf]" = OrderedDict()
        self.leaf_seq = 0
        self.lines: list = []
        self.const_lines: list = []
        self.const_memo: dict = {}
        self.const_val: dict = {}     # const SSA -> (value, width)
        self.wire_val: dict = {}      # wire SSA -> assigned value SSA
        self.reg_next_val: dict = {}  # reg leaf key -> resolved next SSA
        self.reg_init_ssa: dict = {}  # reg leaf key -> init SSA (regreset)
        self.reg_en_val: dict = {}    # reg leaf key -> resolved enable SSA
        self.tmp_n = 0
        self.wire_ssa: dict = {}        # leaf key -> wire SSA (data wires only)
        self.reg_ssa: dict = {}         # leaf key -> Q SSA
        self.reg_next_wire: dict = {}   # leaf key -> next wire SSA
        self.reg_en_wire: dict = {}     # leaf key -> enable wire SSA
        self.inst_out_ssa: dict = {}    # (root, path) -> SSA from instance
        self.bare_port_paths: set = set()
        self.primary_clock_leaf: "Leaf | None" = None
        self.inferred_reset: dict = {}  # leaf key -> sync | async
        self.clock_passthrough_by_mod: dict = {}
        self.clock_canon: dict = {}     # in_clock_key -> canonical input Leaf
        self.reg_cond_en_val: dict = {} # leaf key -> cond_en SSA (pre-reset OR)
        self.decl_scope_depth: dict = {}  # decl name -> enclosing when-stack depth
        self._collected: bool = False
        self._wire_pending: dict = {}   # (root, path) -> wire awaiting assign
        self.stub_ssa: dict = {}        # leaf key -> stubbed extmodule output
        self.node_memo: dict = {}       # (node name, path) -> (ssa, w, signed)
        self.node_busy: set = set()
        self.val_memo: dict = {}        # (id(expr), w, signed) -> (ssa, w, signed)
        self._val_keep: dict = {}       # id(expr) -> expr; keeps temporaries
                                        # alive so id() keys stay unique
        self.inst_info: dict = {}       # inst name -> info dict
        self.mems: dict = {}            # mem name -> info dict
        self.memport_info: dict = {}    # port name -> info dict
        self.reg_info: dict = {}        # reg root -> Reg stmt
        self.inst_names_used: set = set()
        self._ext_fwd_noted: set = set()   # (inst, root, path) already noted
        self._bare_decl_paths: set = set()
        self.inst_width_hints: dict = {}  # (child module name, path) -> width
        self.arg_names_used: set = set()
        self.clock_leaf: "Leaf | None" = None
        self.reset_leaf: "Leaf | None" = None
        # i1-reset variant (pyc has no i1 -> !pyc.reset cast): this function
        # takes its reset port as active-high i1 data and folds the flush into
        # every register bound to it (d = rst?init:d, en |= rst).
        self.flush_rst = False
        self.flush_rst_keys: "frozenset[str]" = frozenset()
        self.flush_rst_leaves: dict = {}   # leaf key -> i1 reset port
        # reset-typed OUTPUT leaves a variant carries as i1 data: a reset net
        # that enters as i1 and leaves through an output port (Diplomacy
        # ClockGroupAggregator auto.in -> auto.out) has no !pyc.reset to
        # return, so the output follows the input's type and the parent
        # hands it on as i1 data too.
        self.flush_rst_out_leaves: set = set()
        self.child_symbols: dict = {}      # module name -> emitted symbol
        self.variant_symbols: dict = {}    # module name -> i1-reset variant
        self.variant_lowers: dict = {}     # (module, keys) -> variant ModuleLower
        self.inst_variant: dict = {}       # instance name -> call child variant
        self.inst_i1_reset: set = set()    # instance leaf key -> i1 argument
        # instance name -> set of child-side output leaf paths that the
        # callee variant returns as i1 (filled by the variant planner)
        self.variant_i1_outs: dict = {}
        self.flush_reg_keys: set = set()   # leaf key -> reset folded into d/en
        self.flush_reg_reset: dict = {}    # leaf key -> reset expression
        self.flush_reg_sig: dict = {}      # leaf key -> resolved i1 flush
        self.flush_reg_init: dict = {}     # leaf key -> init SSA (mux arm)
        self.flush_en_base: dict = {}      # leaf key -> un-flushed enable SSA
        self.flush_en_extra: dict = {}     # leaf key -> enable wire incl. flush
        self.fixmap: dict = {}
        self.stats = {"approx_reset": 0, "approx_clock": 0, "extmod_inst": 0,
                      "dyn_lhs": 0, "dyn_read_err": 0, "default_width": 0,
                      "stubbed_mem": 0, "fold_dead_reg": 0}

    # ---------------- named debug probes ----------------
    def _probe_attr(self, lf: Leaf) -> str:
        """`{pyc.name = ...}` attr-dict for a regex-selected wire/reg leaf."""
        if self.probe_re is None or lf.kind not in ("uint", "sint"):
            return ""
        name = probe_field_name(self.mod.name, lf.full())
        if not self.probe_re.search(name):
            return ""
        self.stats["probe_named"] = self.stats.get("probe_named", 0) + 1
        return f" {{pyc.name = {_mlir_string(name)}}}"

    # ---------------- leaf registry ----------------
    def leaf(self, root: str, path: str, ftype: FirType, is_input: bool = False) -> Leaf:
        key = root + path
        lf = self.leaves.get(key)
        if lf is None:
            lf = Leaf(root, path, ftype, self.leaf_seq)
            self.leaf_seq += 1
            lf.is_input = is_input
            self.leaves[key] = lf
        return lf

    def leaves_of_decl(self, root: str, ftype: FirType, is_input=False) -> list:
        return [self.leaf(root, p, t, is_input) for p, t, _f in ftype.leaves()
                if not (t.kind in ("uint", "sint") and t.width == 0)]

    def port_leaves(self, port: Port) -> list:
        """Leaves of a module port with flip-XOR'd directions (zero-width dropped)."""
        base_in = port.direction == "input"
        out = []
        for p, t, flipped in port.type.leaves():
            if t.kind in ("uint", "sint") and t.width == 0:
                continue
            out.append(self.leaf(port.name, p, t, is_input=(base_in != flipped)))
        return out

    @staticmethod
    def _chain_has_dyn(e: Expr) -> bool:
        cur = e
        while cur is not None and cur.kind in ("subfield", "subindex",
                                               "subaccess"):
            if cur.kind == "subaccess":
                return True
            cur = cur.base
        return False
        if k == "prim":
            return self._resolve_prim(e, w, signed, path)
        raise LowerError(f"resolve: unsupported expr kind {k}")
    @staticmethod
    def _join_path(prefix: str, suffix: str) -> str:
        """Append a leaf suffix (like \"[0]\" or \".f[2]\") to a peeled path."""
        if not suffix:
            return prefix
        if not prefix:
            return suffix
        # suffix may start with '.' or '['; prefix ends with a full segment
        return prefix + suffix
    @staticmethod
    def _peel_ref(e):
        """(root, static path) for a ref/subfield/subindex chain, else None."""
        if e.kind == "ref":
            return e.name, ""
        if e.kind not in ("subfield", "subindex"):
            return None
        parts, cur = [], e
        while cur.kind in ("subfield", "subindex"):
            parts.append(("f", cur.name) if cur.kind == "subfield"
                         else ("i", cur.idx))
            cur = cur.base
        if cur.kind != "ref":
            return None
        parts.reverse()
        path = "".join("." + v if k == "f" else f"[{v}]" for k, v in parts)
        return cur.name, path
    def _clockish_value(self, lf: Leaf, _seen=None) -> str:
        """Resolve a clock/reset leaf to a primary !pyc.clock/!pyc.reset arg."""
        import os as _os
        if _os.environ.get('F2P_TRACE'):
            print('CLKV:', self.mod.name, lf.full(), 'kind', lf.kind,
                  'is_input', lf.is_input, 'ndrivers', len(lf.drivers))
        decl = self.env.decls.get(lf.root)
        if (lf.is_input and isinstance(decl, Port)
                and not self._is_i1_reset_leaf(lf)):
            return self._arg_ssa(lf)
        if lf.kind == "clock":
            # Exact trace under last-connect semantics: through whole-bundle
            # connects and Diplomacy clock pass-throughs down to an input
            # clock port.  The canonical member of its root domain is used so
            # pycc's CheckClockDomainsPass sees one clock per domain.
            kind, tlf = self._resolve_clock_leaf_raw(lf, set())
            kind, tlf = self._resolve_clock_leaf_raw(lf, set())
            if kind == "leaf" and tlf is not None:
                tlf = self.clock_canon.get(tlf.key(), tlf)
                return self._arg_ssa(tlf)
            if kind == "const0":
                return self._arg_ssa(self.pyc_clk_leaf())
        if lf.kind in ("reset", "asyncreset"):
            net = self._reset_leaf_ssa(lf)
            if net is not None:
                return net
        seen = _seen or set()
        k = lf.key()
        if k in seen:
            raise LowerError(f"clockish cycle at {lf.full()}")
        seen.add(k)
        # A clock/reset produced by an instance (e.g. an ext clock gate) is a
        # real net, not a reference to the primary clock.
        for cond, val, _rel in lf.drivers:
            if cond is not None or val is None:
                continue
            peeled = self._peel_ref(val)
            if peeled is None:
                continue
            root, path = peeled
            if root in self.inst_info and (
                    not self.stub_extmodules
                    or self._ext_kept(self.inst_info[root]["module"])):
                ssa = self.inst_out_ssa.get((root, path))
                if ssa is not None:
                    return ssa
        # single unconditional passthrough driver?
        passthrough = None
        ok = True
        for cond, val, _rel in lf.drivers:
            if cond is None and val is not None and val.kind == "ref":
                passthrough = val.name
            else:
                ok = False
                break
        if ok and passthrough is not None and passthrough != lf.root:
            decl = self.env.decls.get(passthrough)
            if decl is not None and not isinstance(decl, (MemPort, MemDecl)):
                target_kind = None
                if isinstance(decl, Port):
                    target_kind = decl.type.kind
                elif isinstance(decl, (Wire, Reg)):
                    target_kind = decl.type.kind
                if target_kind in ("clock", "reset", "asyncreset"):
                    tlf = self.leaf(passthrough, "", decl.type,
                                    is_input=isinstance(decl, Port)
                                    and decl.direction == "input")
                    return self._clockish_value(tlf, seen)
        # approximation: primary clock/reset, else the tie-off args
        primary = self.clock_leaf if lf.kind == "clock" else self.reset_leaf
        if primary is not None and self._is_i1_reset_leaf(primary):
            primary = None      # converted to data: fall back to the tie-off
        if primary is None:
            tie = self.pyc_clk_leaf() if lf.kind == "clock" else self.pyc_rst_leaf()
            self.stats["approx_clock"] += 1
            self.note("approx_clock",
                      f"{self.mod.name}.{lf.full()}: clockish drivers "
                      f"({len(lf.drivers)}) -> {tie.root} tie-off")
            return self._arg_ssa(tie)
        self.stats["approx_clock"] += 1
        self.note("approx_clock",
                  f"{self.mod.name}.{lf.full()}: clockish drivers "
                  f"({len(lf.drivers)}) -> primary {primary.root}")
        return self._arg_ssa(primary)

    def _cond_for_root(self, root: str, cond_stack: tuple, extra=None):
        """Effective guard for a connect/invalidate targeting `root` inside
        `cond_stack`, per FIRRTL ExpandWhens semantics: enclosing `when` blocks
        outside `root`'s declaration scope do NOT guard assignments to `root`."""
        d = self.decl_scope_depth.get(root, 0)
        c = None
        for ce in cond_stack[d:]:
            c = ce if c is None else Expr(kind="prim", op="and", args=[c, ce])
        if extra is None:
            return c
        if c is None:
            return extra
        return Expr(kind="prim", op="and", args=[c, extra])
    def _resolve_clock_expr_raw(self, val: Expr, rel: str, seen: set) -> tuple:
        if val is None:
            return ("const0", None)
        if val.kind == "prim":
            if val.op == "asClock":
                a0 = val.args[0]
                if a0.kind == "lit" and a0.value == 0:
                    return ("const0", None)
                return ("approx", None)
            if val.op == "validif":
                return self._resolve_clock_expr_raw(val.args[1], rel, seen)
            return ("approx", None)
        if val.kind in ("ref", "subfield", "subindex"):
            if self._chain_has_dyn(val):
                return ("approx", None)
            root, p = self._peel_static(val)
            full_path = self._join_path(p, rel)
            decl = self.env.decls.get(root)
            if isinstance(decl, Node):
                nk = ("node", root, full_path)
                if nk in seen:
                    return ("approx", None)
                return self._resolve_clock_expr_raw(decl.expr, full_path, seen | {nk})
            if isinstance(decl, Port):
                try:
                    t = self._nav(decl.type, full_path, root)
                except LowerError:
                    return ("approx", None)
                if t.kind != "clock":
                    return ("approx", None)
                tlf = self.leaves.get(root + full_path)
                if tlf is None:
                    tlf = self.leaf(root, full_path, t)
                if tlf.is_input:
                    return ("leaf", tlf)
                return self._resolve_clock_leaf_raw(tlf, seen)
            if isinstance(decl, Wire):
                try:
                    t = self._nav(decl.type, full_path, root)
                except LowerError:
                    return ("approx", None)
                if t.kind != "clock":
                    return ("approx", None)
                tlf = self.leaves.get(root + full_path)
                if tlf is None:
                    tlf = self.leaf(root, full_path, t)
                return self._resolve_clock_leaf_raw(tlf, seen)
            if isinstance(decl, Inst):
                info = self.inst_info.get(root)
                if info is None:
                    return ("approx", None)
                child_mod_name = info["module"].name
                child_out_key = full_path[1:] if full_path.startswith(".") else full_path
                child_map = self.clock_passthrough_by_mod.get(child_mod_name)
                if child_map is None or child_out_key not in child_map:
                    return ("approx", None)
                child_in_key = child_map[child_out_key]
                if child_in_key == "__const0__":
                    return ("const0", None)
                parent_in_lf = self.leaves.get(f"{root}.{child_in_key}")
                if parent_in_lf is None:
                    return ("approx", None)
                return self._resolve_clock_leaf_raw(parent_in_lf, seen)
        return ("approx", None)
    # ---------------- pass A: collect ----------------
    def collect(self) -> None:
        for p in self.mod.ports:
            if p.direction != "input":
                continue
            if p.type.kind == "clock" and self.clock_leaf is None:
                self.clock_leaf = self.leaf(p.name, "", p.type, is_input=True)
            if p.type.kind in ("reset", "asyncreset") and self.reset_leaf is None:
                self.reset_leaf = self.leaf(p.name, "", p.type, is_input=True)
        for p in self.mod.ports:
            # snapshot bare-ness BEFORE _infer_widths()/hints patch the types
            for _pp, pt, _pf in p.type.leaves():
                if pt.kind in ("uint", "sint") and pt.width is not None \
                        and pt.width < 0:
                    self.bare_port_paths.add((p.name, _pp))
                    self._bare_decl_paths.add((p.name, _pp))
            self.port_leaves(p)
        for _dn, _dd in self.env.decls.items():
            if isinstance(_dd, (Wire, Reg, MemDecl)):
                _dt = getattr(_dd, "type", None)
                if _dt is not None:
                    for _pp, pt, _pf in _dt.leaves():
                        if pt.kind in ("uint", "sint") and pt.width is not None \
                                and pt.width < 0:
                            self._bare_decl_paths.add((_dn, _pp))
        self._collect(self.mod.body, ())
        self._infer_widths()

    def _collect(self, stmts, cond_stack: tuple) -> None:
        for s in stmts:
            if isinstance(s, Wire):
                self.decl_scope_depth[s.name] = len(cond_stack)
                self.leaves_of_decl(s.name, s.type)
            elif isinstance(s, Reg):
                self.decl_scope_depth[s.name] = len(cond_stack)
                self.reg_info[s.name] = s
                self.leaves_of_decl(s.name, s.type)
            elif isinstance(s, Node):
                pass
            elif isinstance(s, Inst):
                self.decl_scope_depth[s.name] = len(cond_stack)
                sub = self.circuit.modules[s.module]
                ins, outs = [], []
                for p in sub.ports:
                    base_in = p.direction == "input"
                    for path, t, flipped in p.type.leaves():
                        if t.kind in ("uint", "sint") and t.width == 0:
                            continue
                        # embed the port name: scalar ports (clock/reset)
                        # would otherwise collide on the empty field path
                        lf = self.leaf(s.name, f".{p.name}" + path, t,
                                       is_input=(base_in != flipped))
                        (ins if lf.is_input else outs).append(lf)
                self.inst_info[s.name] = {
                    "inst": s, "module": sub, "in": ins, "out": outs,
                    "symbol": (_ext_symbol(sub) if sub.ext else
                               self.child_symbols.get(sub.name,
                                                      self.child_symbol(sub)))}
            elif isinstance(s, MemDecl):
                self.decl_scope_depth[s.name] = len(cond_stack)
                self._collect_mem(s)
            elif isinstance(s, MemPort):
                # A memory port writes to `s.mem`, so its effective guard is
                # relative to the memory's declaration scope, not the port's.
                self.decl_scope_depth[s.name] = self.decl_scope_depth.get(s.mem, 0)
                self.memport_info[s.name] = {
                    "decl": s,
                    "cond": self._cond_for_root(s.name, cond_stack),
                    "writes": [],
                    "has_write": False,
                }
            elif isinstance(s, Connect):
                self._collect_connect(s, cond_stack)
            elif isinstance(s, Invalidate):
                for kind, lf, extra, _sfx in self._lhs_leaf_list(s.expr,
                                                                True):
                    if lf.is_input or kind == "memport":
                        continue  # invalidate on an input / write port: no-op
                    c = self._cond_for_root(lf.root, cond_stack, extra)
                    self._add_driver(kind, lf, c, None, "")
            elif isinstance(s, When):
                self._collect(s.then, cond_stack + (s.cond,))
                if s.els:
                    nc = Expr(kind="prim", op="not", args=[s.cond])
                    self._collect(s.els, cond_stack + (nc,))
            elif isinstance(s, Skip):
                pass
            else:
                raise LowerError(f"collect: unsupported stmt {type(s).__name__}")
    def _collect_inst(self, s: Inst) -> None:
        sub = self.circuit.modules[s.module]
        ins, outs = [], []
        for p in sub.ports:
            base_in = p.direction == "input"
            for path, t, flipped in p.type.leaves():
                if t.kind in ("uint", "sint") and t.width == 0:
                    continue
                # embed the port name: scalar ports (clock/reset)
                # would otherwise collide on the empty field path
                lf = self.leaf(s.name, f".{p.name}" + path, t,
                               is_input=(base_in != flipped))
                (ins if lf.is_input else outs).append(lf)
        self.inst_info[s.name] = {
            "inst": s, "module": sub, "in": ins, "out": outs,
            "symbol": (_ext_symbol(sub) if sub.ext else
                       self.child_symbols.get(sub.name,
                                              self.child_symbol(sub)))}

    def sync_leaf_widths_from_types(self) -> None:
        """Final pass: re-read each leaf's width from its nav'd type, so
        leaves created before later inference rounds get the final width."""
        for lf in self.leaves.values():
            if lf.is_clockish or lf.leaf_id in ("clk", "rst"):
                continue
            try:
                t = self._nav(self.env.types[lf.root], lf.path, lf.root)
            except (LowerError, KeyError):
                continue
            if t is not None and t.kind in ("uint", "sint") and t.width >= 0:
                if lf.width != t.width:
                    lf.width = t.width
                    lf.is_zw = (t.width == 0)

    def _coerce_type_widths(self, t: FirType) -> None:
        """Recursively coerce unresolved bare scalar widths (< 0) to 1.

        Explicit zero-width types (`UInt<0>` / `SInt<0>`, width == 0) must keep
        width 0 so leaf lookups recognize them as zero-width (`is_zw`) instead
        of trying to look up a non-existent wire/reg SSA.
        """
        if t is None:
            return
        if t.kind in ("uint", "sint") and t.width < 0:
            t.width = 1
        elif t.kind == "bundle":
            for _n, _fl, ft in t.fields:
                self._coerce_type_widths(ft)
        elif t.kind == "vector":
            self._coerce_type_widths(t.elem)

    def _infer_widths(self) -> None:
        """Width-less FIRRTL scalars (`UInt` bare) infer from usage and
        drivers: bits()/eq-neq/connect pair constraints propagate through a
        fixed point (covers bare ports too), then first-driver typing covers
        wires/regs/output ports; undriven defaults to 1."""
        cons: list = []   # ("bits", chain_expr, lb) | ("pair", e1, e2)
        LB: dict = {}     # (root, path) -> inferred width for bare chains only

        def chain_key(e0):
            stack = [e0]
            seen = set()
            while stack:
                e = stack.pop()
                if e is None or id(e) in seen:
                    continue
                seen.add(id(e))
                try:
                    root, path = self._peel_static(e)
                except LowerError:
                    # width-max ops propagate the lower bound to operands
                    if e.kind == "prim" and e.op in ("and", "or", "xor", "not"):
                        stack.extend(e.args)
                    continue
                decl = self.env.decls.get(root)
                if decl is None:
                    return None
                if isinstance(decl, Node):
                    stack.append(decl.expr)
                    continue
                if not isinstance(decl, (Port, Wire, Reg, MemPort)):
                    return None  # inst roots: widths not ours to infer here
                return (root, path)
            return None

        BARE0: set = set()  # leaves that were width-less in the source FIR
        for _lf in self.leaves.values():
            try:
                _bt = self._nav(self.env.types[_lf.root], _lf.path, _lf.root)
            except (LowerError, KeyError):
                continue
            if _bt is not None and _bt.kind in ("uint", "sint") and _bt.width < 0:
                BARE0.add((_lf.root, _lf.path))

        def nom_width(key):
            root, path = key
            if key in BARE0:
                return -1  # inferred, not declared: never authoritative
            try:
                t = self._nav(self.env.types[root], path, root)
                return t.width if t.kind in ("uint", "sint") else None
            except (LowerError, KeyError):
                return None

        def propagate_bits(e0, need0):
            import os as _os
            _dbg = _os.environ.get('F2P_TRACE') and self.mod.name == 'TageTable'
            if _dbg:
                print('PBITS:', str(e0)[:60], 'need', need0)
            """Push a width lower bound through width-monotone prim chains
            and node aliases onto the underlying bare leaves.  Returns True
            when any lower bound grew."""
            changed = False
            stack = [(e0, need0)]
            seen = set()
            import os as _os
            _dbg = _os.environ.get('F2P_DEBUG') and self.mod.name == 'TageTable'
            while stack:
                cur, need = stack.pop()
                if cur is None or need <= 0:
                    continue
                ck = (id(cur), need)
                if ck in seen:
                    continue
                seen.add(ck)
                if _dbg:
                    print('  prop:', str(cur)[:60], 'need', need)
                try:
                    root, path = self._peel_static(cur)
                except LowerError:
                    if cur.kind == "prim":
                        op = cur.op
                        if op in ("and", "or", "xor", "not"):
                            for a in cur.args:
                                stack.append((a, need))
                        elif op == "tail":
                            stack.append((cur.args[0], need + cur.consts[0]))
                        elif op == "shr":
                            stack.append((cur.args[0],
                                          need + max(cur.consts[0], 1) - 1 + 1))
                        elif op == "mux":
                            stack.append((cur.args[1], need))
                            stack.append((cur.args[2], need))
                        elif op == "cat":
                            wa = tb = None
                            try:
                                from fir2pyc.lower import expr_type as _et
                            except ImportError:
                                pass
                            # conservative split: bound both parts by need
                            for a in cur.args:
                                stack.append((a, need))
                        elif op in ("head", "pad", "shl", "cvt", "dshr"):
                            stack.append((cur.args[0], need))
                        continue
                    continue
                decl = self.env.decls.get(root)
                if decl is None:
                    continue
                if isinstance(decl, Node):
                    stack.append((decl.expr, need))
                    continue
                if not isinstance(decl, (Port, Wire, Reg)):
                    continue
                key = (root, path)
                nw = nom_width(key)
                if nw is not None and nw >= 0:
                    continue  # declared width is authoritative: FIRRTL bits()
                    # constraints never widen an explicit decl (patching it
                    # desyncs decl widths from Env's pre-inference node type
                    # snapshots and truncates shl arms -- DivSqrtRawFN_small
                    # rem_Z/sigX_Z bug).  Bare decls (nw < 0) still infer.
                if need > LB.get(key, -1):
                    LB[key] = need
                    changed = True
            return changed

        def width_of(e):
            key = chain_key(e)
            if key is not None and key in LB:
                return LB[key]
            try:
                t = expr_type(e, self.env)
                return t.width if t.kind in ("uint", "sint") else None
            except LowerError:
                return None

        def walk_expr(e):
            if e is None or e.kind in ("lit", "ref"):
                return
            if e.kind in ("subfield", "subindex"):
                walk_expr(e.base)
                return
            if e.kind == "subaccess":
                walk_expr(e.base)
                walk_expr(e.index)
                return
            if e.op == "bits":
                cons.append(("bits", e.args[0], e.consts[0] + 1))
            elif e.op in ("eq", "neq"):
                cons.append(("pair", e.args[0], e.args[1]))
            for a in e.args:
                walk_expr(a)

        def walk_stmts(sts):
            for st in sts:
                if isinstance(st, Node):
                    walk_expr(st.expr)
                elif isinstance(st, Connect):
                    # one-directional: LHS absorbs the RHS width (FIRRTL
                    # pads/truncates the RHS to the LHS width)
                    cons.append(("conn", st.lhs, st.rhs))
                    walk_expr(st.rhs)
                elif isinstance(st, When):
                    walk_expr(st.cond)
                    walk_stmts(st.then)
                    if st.els:
                        walk_stmts(st.els)
                elif isinstance(st, Reg):
                    walk_expr(st.init)
        walk_stmts(self.mod.body)

        import os as _os
        if _os.environ.get('F2P_DEBUG') and self.mod.name == 'TageTable':
            for i, c in enumerate(cons):
                if '_tag_T_3' in str(c[1]):
                    print('CONS idx', i, ':', c[0], str(c[1])[:70], c[2])
            print('total cons:', len(cons))
        # seed init-width lower bounds: a bare reg must hold its reset
        # init literal (FIRRTL InferWidths)
        for _dn, _dd in self.env.decls.items():
            if not isinstance(_dd, Reg) or _dd.init is None:
                continue
            _dt = _dd.type if hasattr(_dd, "type") else None
            if _dt is None or _dt.kind not in ("uint", "sint") \
                    or _dt.width >= 0:
                continue
            try:
                _it = expr_type(_dd.init, self.env)
            except LowerError:
                continue
            if _it.kind in ("uint", "sint") and _it.width > 0:
                _k = (_dn, "")
                LB[_k] = max(LB.get(_k, -1), _it.width)
        def refresh_types():
            """Apply current lower bounds to bare decl types and re-type Nodes
            (definition order), so a node like shr(bare_wire, n) is re-derived
            once the wire's width is known instead of keeping the clamped
            width snapshotted while the operand was still bare."""
            _chg = False
            for (_r, _p), _w in LB.items():
                try:
                    _t = self._nav(self.env.types[_r], _p, _r)
                except (LowerError, KeyError):
                    continue
                if _t.kind in ("uint", "sint") and _t.width < _w:
                    _t.width = _w
            for _nm, _dc in self.env.decls.items():
                if not isinstance(_dc, Node):
                    continue
                try:
                    _nt = expr_type(_dc.expr, self.env)
                except LowerError:
                    continue
                if _nt is not None:
                    _old = self.env.types.get(_nm)
                    if _old is None or _old.kind != _nt.kind \
                            or getattr(_old, "width", None) != _nt.width:
                        _chg = True
                    self.env.types[_nm] = _nt
            return _chg

        refresh_types()  # LB seeds (e.g. init widths) may already resolve nodes
        for _round in range(16):
            changed = False
            for c in cons:
                if c[0] == "bits":
                    changed |= propagate_bits(c[1], c[2])
                elif c[0] == "conn":
                    ka = chain_key(c[1])
                    nwa = nom_width(ka) if ka is not None else None
                    # A width-less decl types as -1, which is not a concrete
                    # width: only a positive nominal width is authoritative,
                    # so bare wires absorb their driver's width.
                    if ka is None or (nwa is not None and nwa >= 1):
                        continue  # concrete LHS width is authoritative
                    wa = width_of(c[2])
                    if wa is not None and wa >= 1 and wa > LB.get(ka, -1):
                        LB[ka] = wa
                        changed = True
                else:
                    ka, kb = chain_key(c[1]), chain_key(c[2])
                    if ka is None and kb is None:
                        continue
                    wa, wb = width_of(c[1]), width_of(c[2])
                    cands = [x for x in (wa, wb) if x is not None]
                    if not cands:
                        continue
                    m = max(cands)
                    for key in (ka, kb):
                        # bare chains take the comparison width as their
                        # inferred width; concrete decls pad operands at use
                        if key is None or nom_width(key) is not None:
                            continue
                        if m > LB.get(key, -1):
                            LB[key] = m
                            changed = True
            _rchg = refresh_types()
            if not changed and not _rchg:
                break
        import os as _os2
        if _os.environ.get('F2P_DEBUG') and self.mod.name == 'TageTable':
            print('LB after fixpoint (tag-related):')
            for k, w in sorted(LB.items()):
                if 'tag' in k[0] or 'ghist' in k[0] or 'update' in k[0]:
                    print('  LB', k, '=', w)
            for nn in ('_tag_T', '_tag_T_1', '_tag_T_2', '_tag_T_3', 'tag_history', 'tag_history_1', 'update_tag'):
                t = self.env.types.get(nn)
                print('  type', nn, '=', t.width if t is not None and t.kind in ('uint','sint') else (t.kind if t else None))

        for key, w in LB.items():
            root, path = key
            try:
                t = self._nav(self.env.types[root], path, root)
                if t.kind in ("uint", "sint") and t.width < w:
                    t.width = w
            except (LowerError, KeyError):
                continue
        # sync bare leaves from their (possibly patched) declared types
        for lf in self.leaves.values():
            if not getattr(lf, "bare", False):
                continue
            try:
                t = self._nav(self.env.types[lf.root], lf.path, lf.root)
            except (LowerError, KeyError):
                continue
            if t.kind in ("uint", "sint") and t.width >= 0 and lf.width != t.width:
                lf.width = t.width
                lf.is_zw = False

        for name, decl in self.env.decls.items():
            is_out_port = isinstance(decl, Port) and decl.direction == "output"
            if not isinstance(decl, (Wire, Reg)) and not is_out_port:
                continue
            t = decl.type
            if t.kind not in ("uint", "sint") or t.width >= 0:
                continue  # width known
            w = None
            for key, lf in self.leaves.items():
                if lf.root != name:
                    continue
                # FIRRTL InferWidths: a REG must also hold its reset INIT
                # value -> the init literal width is a width lower bound
                if isinstance(decl, Reg) and getattr(decl, "init", None) is not None:
                    try:
                        it = expr_type(decl.init, self.env)
                    except LowerError:
                        it = None
                    if it is not None and it.kind in ("uint", "sint") \
                            and it.width and it.width > 0:
                        w = it.width if w is None else max(w, it.width)
                for _c, v, _r in lf.drivers:
                    if v is None:
                        continue
                    try:
                        tv = expr_type(v, self.env)
                    except LowerError:
                        continue
                    # FIRRTL InferWidths: the wire must hold ANY driver's
                    # value -> take the MAX driver width, not the first
                    if tv.kind in ("uint", "sint") and tv.width and \
                            tv.width > 0:
                        w = tv.width if w is None else max(w, tv.width)
            # w=None may mean an untyped forward ref; leave widthless for retry.
            if w is not None:
                t.width = w

        # Flipped scalar leaves of bundle ports: infer width from their drivers.
        for lf in self.leaves.values():
            if lf.is_input or lf.kind not in ("uint", "sint"):
                continue
            try:
                t = self._nav(self.env.types.get(lf.root), lf.path, lf.root)
            except (LowerError, KeyError):
                continue
            if t is None or t.kind not in ("uint", "sint") or t.width >= 0:
                continue
            w = None
            for _c, v, _r in lf.drivers:
                if v is None:
                    continue
                try:
                    tv = expr_type(v, self.env)
                    if _r:
                        tv = self._nav(tv, _r, str(v))
                except (LowerError, KeyError):
                    continue
                if tv is not None and tv.kind in ("uint", "sint") \
                        and tv.width and tv.width > 0:
                    w = tv.width if w is None else max(w, tv.width)
            if w is not None:
                lf.width = w
                lf.is_zw = False
                self._patch_type_width(self.env.types.get(lf.root), lf.path, w)

        # sync inferred widths into every leaf (ports included)
        for lf in self.leaves.values():
            decl = self.env.decls.get(lf.root)
            if decl is None or not hasattr(decl, "type"):
                continue
            try:
                t = self._nav(decl.type, lf.path, lf.root)
            except LowerError:
                continue
            if t.kind in ("uint", "sint"):
                lf.width = t.width
                lf.is_zw = (t.kind in ("uint", "sint") and t.width == 0)

        # Node types were snapshotted by the initial walk -- i.e. BEFORE the
        # bare-decl widths patched above.  A node typed from a 32-bit fallback
        # keeps that stale width forever, and every consumer materialises
        # through it: Rocket's next-PC `add(asSInt(mem_reg_pc), imm)` was typed
        # 33 while the pc really is 40 bits, so `tail(...,1)` became
        # trunc i41->i33 / extract[31:0] / sext i32->i40 and bit31 was
        # replicated into the PC high byte.  Recompute them now that all
        # widths are final, in insertion (definition) order.
        for name, decl in self.env.decls.items():
            if not isinstance(decl, Node):
                continue
            try:
                t = expr_type(decl.expr, self.env)
            except LowerError:
                continue
            if t is not None:
                self.env.types[name] = t

    def _static_chains(self, e):
        """Yield (root_name, static_path) for every ref-rooted static chain
        inside an expression tree (prims recursed, subaccess skipped)."""
        stack = [e]
        while stack:
            cur = stack.pop()
            if cur is None:
                continue
            if cur.kind == "ref":
                yield cur.name, ""
            elif cur.kind in ("subfield", "subindex"):
                chain = []
                c2 = cur
                while c2.kind in ("subfield", "subindex"):
                    chain.append("." + c2.name if c2.kind == "subfield"
                                 else f"[{c2.idx}]")
                    c2 = c2.base
                if c2.kind == "ref":
                    chain.reverse()
                    yield c2.name, "".join(chain)
                elif c2.kind == "prim":
                    stack.append(c2)
            elif cur.kind == "prim":
                stack.extend(cur.args)

    def refresh_inst_hints(self) -> None:
        """Re-derive child port width hints from this module's known leaf
        widths: inst input drivers take the value width (navigating bundle
        relative suffix `_r`); inst output reads take the consumer leaf width."""
        self.inst_width_hints = {}
        for lf in self.leaves.values():

            if lf.kind not in ("uint", "sint"):
                continue
            w = lf.width
            info = self.inst_info.get(lf.root)
            if lf.is_input and info is not None and not info["module"].ext:
                # A widthless child port may have been orphan-coerced to 1;
                # the declared port type is the authority.  Type unresolved
                # instance inputs from their own driver evidence (FIRRTL
                # InferWidths flows the parent connect into the port).
                root_t = self.env.types.get(lf.root)
                declared = False
                if root_t is not None:
                    try:
                        dt = self._nav(root_t, lf.path, lf.root)
                        declared = (dt.kind in ("uint", "sint")
                                    and dt.width is not None
                                    and dt.width >= 0)
                    except LowerError:
                        declared = False
                if not declared:
                    w = None
                    for _c, v, _r in lf.drivers:
                        if v is None:
                            continue
                        try:
                            tv = expr_type(v, self.env)
                        except LowerError:
                            continue
                        if tv is None:
                            continue
                        if tv.kind in ("uint", "sint"):
                            cand = tv.width if tv.width and tv.width > 0 else None
                        elif tv.kind == "bundle":
                            # Bundle bulk connect: descend the residual suffix.
                            cand = None
                            segs = _path_segments(lf.path)
                            for k in range(1, len(segs) + 1):
                                try:
                                    st = self._nav(tv, "".join(segs[k:]),
                                                   lf.root)
                                except (LowerError, KeyError):
                                    continue
                                if st is not None and st.kind in ("uint",
                                                                  "sint") \
                                        and st.width is not None \
                                        and st.width > 0:
                                    cand = st.width
                                    break
                        else:
                            cand = None
                        if cand is not None and cand > 0 \
                                and (w is None or cand > w):
                            w = cand
                    if w is not None and w >= 1:
                        lf.width = w
                        lf.is_zw = False
                        self._patch_type_width(self.env.types.get(lf.root),
                                               lf.path, w)
            if w is None or w < 1:
                continue
            info = self.inst_info.get(lf.root)
            if info is not None and lf.is_input and not info["module"].ext:
                ch = info["module"]
                # A child input port must hold ANY driver's value (FIRRTL
                # InferWidths connect rule).  Navigate `_r` so bundle connects
                # (e.g. `connect frontend.io.cpu, core.io.ifu`) type the exact
                # scalar leaf rather than the enclosing bundle.
                w_in = None
                for _c, v, _r in lf.drivers:
                    if v is None:
                        continue
                    try:
                        tv = expr_type(v, self.env)
                        if _r:
                            tv = self._nav(tv, _r, str(v))
                    except (LowerError, KeyError):
                        continue
                    if tv.kind in ("uint", "sint") and tv.width is not None and tv.width > 0:
                        if w_in is None or tv.width > w_in:
                            w_in = tv.width
                if w_in is not None and w_in >= 1:
                    pname, subpath = _split_first_seg(lf.path)
                    key = (ch.name, pname, subpath)
                    cur = self.inst_width_hints.get(key)
                    if cur is None or w_in > cur:
                        self.inst_width_hints[key] = w_in
            # Consumer width for child output ports read by this leaf's drivers:
            # use the resolved FirType width (not the ORPHAN_FB placeholder 1).
            try:
                t_lf = self._nav(self.env.types[lf.root], lf.path, lf.root)
                w = t_lf.width if (t_lf is not None and t_lf.kind in ("uint", "sint")) else None
            except (LowerError, KeyError):
                w = None
            if w is None or w < 1:
                continue
            for _c, v, _r in lf.drivers:
                if v is None:
                    continue
                for r, p in self._static_chains(v):
                    ri = self.inst_info.get(r)
                    if ri is not None and not ri["module"].ext:
                        ch = ri["module"]
                        full_p = self._join_path(p, _r) if _r else p
                        pname, subpath = _split_first_seg(full_p)
                        key = (ch.name, pname, subpath)
                        cur = self.inst_width_hints.get(key)
                        if cur is None or w > cur:
                            self.inst_width_hints[key] = w

    def apply_port_width_hints(self, hints: dict, module_name: str) -> None:
        """Patch bare-UInt port leaf widths from parent instance-point evidence."""
        for (mname, port_name, path), w in hints.items():
            if mname != module_name or w is None or w < 1:
                continue
            lf = self.leaves.get(port_name + path)
            if lf is None or lf.kind not in ("uint", "sint"):
                continue
            if (lf.root, lf.path) not in self.bare_port_paths:
                # Declared width: FIRRTL truncates a wider driver into the
                # port, so a parent driver is NOT a lower bound here.
                continue
            try:
                t = self._nav(self.env.types[lf.root], lf.path, lf.root)
            except (LowerError, KeyError):
                continue
            if t.kind not in ("uint", "sint") or t.width >= w:
                continue
            lf.width = w
            lf.is_zw = False
            self._patch_type_width(self.env.types.get(lf.root),
                                   lf.path, w)

    def default_unresolved_widths(self) -> None:
        """Orphan fallback: bare scalars still unresolved emit width 1
        (documented unsound; only safe for modules with no instance points)."""
        for lf in self.leaves.values():
            if lf.kind in ("uint", "sint"):
                try:
                    t = self._nav(self.env.types[lf.root], lf.path, lf.root)
                except (LowerError, KeyError):
                    t = None
                if lf.width < 1 or (t is not None and t.kind in ("uint", "sint") and t.width < 0):
                    lf.width = 1
                    lf.is_zw = False
                    self.stats["default_width"] += 1
                    self.note("default_width", f"{lf.full()}: width defaulted to 1")
        for name, t in self.env.types.items():
            if t is not None:
                self._coerce_type_widths(t)
        for decl in self.env.decls.values():
            if isinstance(decl, MemDecl) and decl.type is not None:
                self._coerce_type_widths(decl.type)

    def _patch_type_width(self, t: FirType, path: str, w: int) -> None:
        """Set the width of the scalar at `path` inside aggregate type t."""
        if t is None:
            return
        cur = t
        segs = _path_segments(path)
        if not segs:
            if cur.kind in ("uint", "sint"):
                cur.width = w
            return
        for i, seg in enumerate(segs):
            last = i == len(segs) - 1
            if seg.startswith("."):
                name = seg[1:]
                nxt = None
                for n, _fl, ft in cur.fields:
                    if n == name:
                        nxt = ft
                        break
                if nxt is None:
                    return
                if last:
                    nxt.width = w
                cur = nxt
            else:
                if last:
                    cur.elem.width = w
                cur = cur.elem


    def _add_driver(self, kind, lf, cond, val, suffix: str = "") -> None:
        rel = ""
        if val is not None:
            try:
                tval = expr_type(val, self.env)
            except LowerError:
                tval = None
            if tval is not None and tval.kind in ("bundle", "vector"):
                rel = lf.path[len(suffix):]
            else:
                rel = ""  # scalar RHS ignores the leaf path
        if kind == "memport":
            self.memport_info[lf.root]["writes"].append((cond, lf.path, val, rel))
            self.memport_info[lf.root]["has_write"] = True
            return
        lf.drivers.append((cond, val, rel))

    def _collect_connect(self, s: Connect, cond_stack: tuple) -> None:
        for kind, lf, extra, suffix in self._lhs_leaf_list(s.lhs):
            if kind == "rev":
                # FIRRTL aggregate connect: flipped members transfer in the
                # opposite direction, i.e. the RHS leaf is driven from here.
                # When the RHS is an expression (not a static ref) there is no
                # drivable target: skip the reverse transfer for that leaf.
                try:
                    rroot, rpath = self._peel_static(s.rhs)
                except LowerError:
                    continue
                rdecl = self.env.decls.get(rroot)
                if rdecl is None or isinstance(rdecl, Node):
                    continue  # no drivable reverse target (node/mem rhs)
                rel = lf.path[len(suffix):]
                rfull = self._join_path(rpath, rel)
                rt = self._nav(self._decl_type(rdecl, rroot), rfull, rroot)
                if rt.kind in ("bundle", "vector"):
                    continue  # deeper mixed aggregate: handled per leaf
                rlf = self.leaf(rroot, rfull, rt)
                if isinstance(rdecl, (Port, Inst)):
                    # Reverse transfer is legal iff the RHS leaf is drivable
                    # from this module: an *output* port field or an *input*
                    # field of the instance.  Module inputs and instance
                    # outputs are driven from outside -> no-op.  (Skipping
                    # unconditionally dropped connections like
                    # `connect ibuf.io.imem, io.imem.resp`, whose reverse
                    # field io.imem.resp.ready <- ibuf.io.imem.ready left the
                    # module output tied to constant 0.)
                    try:
                        self._leaf_kind(rdecl, rlf)
                    except LowerError:
                        continue
                rc = self._cond_for_root(rroot, cond_stack, extra)
                rlf.drivers.append(
                    (rc, self._rebase(Expr(kind="ref", name=lf.root), lf.path), ""))
                continue
            c = self._cond_for_root(lf.root, cond_stack, extra)
            self._add_driver(kind, lf, c, s.rhs, suffix)

    def _lhs_leaf_list(self, e: Expr, for_invalidate: bool = False) -> list:
        """[(kind, leaf, extra_cond_or_None, suffix)] for a connect/invalidate
        LHS.  With for_invalidate, leaves that cannot be driven (module input
        ports, instance outputs) are skipped instead of raising: invalidating
        them is a legal don't-care hint."""
        # peel the access chain
        chain = []
        cur = e
        while cur.kind in ("subfield", "subindex", "subaccess"):
            chain.append(cur)
            cur = cur.base
        if cur.kind != "ref":
            raise LowerError(f"connect LHS not rooted at a name: {e}")
        rootname = cur.name
        chain.reverse()
        decl = self.env.decls.get(rootname)
        if decl is None:
            raise LowerError(f"connect LHS undeclared {rootname!r}")
        # walk static prefix; on subaccess expand per-element with extra cond
        consumed = 0
        for link in chain:
            if link.kind == "subaccess":
                break
            consumed += 1
        prefix = chain[:consumed]
        rest = chain[consumed:]
        suffix = ""
        for link in prefix:
            if link.kind == "subfield":
                suffix += "." + link.name
            else:
                suffix += f"[{link.idx}]"
        base_t = self._decl_type(decl, rootname)
        out = []
        if not rest:
            t_at = self._nav(base_t, suffix, rootname)
            for path, t, f in t_at.leaves(suffix):
                if t.kind in ("uint", "sint") and t.width == 0:
                    continue
                if isinstance(decl, Wire) and f and path != suffix:
                    # Wire-rooted bulk connect: a flipped sub-leaf is
                    # reverse-flow -- forward-driving it fabricates
                    # combinational cycles.  It is also the *sink* of the
                    # mirrored leaf on the RHS, so hand it to the reverse
                    # transfer instead of dropping it: Rocket's
                    # `in <= auto.in` is how BootROM drives its `d` channel
                    # back to the module port, and dropping it left the
                    # whole ROM lookup dangling behind a constant 0.
                    if not for_invalidate:
                        out.append(("rev", self.leaf(rootname, path, t),
                                    None, suffix))
                    continue
                lf = self.leaf(rootname, path, t)
                try:
                    kind = self._leaf_kind(decl, lf)
                except LowerError:
                    if for_invalidate:
                        continue
                    kind = "rev"  # mixed-direction aggregate member
                out.append((kind, lf, None, suffix))
            return out
        dyn_links = [lk for lk in rest if lk.kind == "subaccess"]
        rest_static = ""
        for lk in rest:
            if lk.kind == "subfield":
                rest_static += "." + lk.name
            elif lk.kind == "subindex":
                rest_static += f"[{lk.idx}]"
        self.stats["dyn_lhs"] += 1
        pre_t = self._nav(base_t, suffix, rootname)
        # walk dims: after each subaccess the type must be vector (or final)
        dims = []
        t_cur = pre_t
        for lk in dyn_links:
            if t_cur.kind != "vector":
                raise LowerError(
                    f"dynamic LHS index on non-vector at {rootname}{suffix}")
            dims.append((lk.index, t_cur.size))
            t_cur = t_cur.elem
        if rest_static:
            t_cur = self._nav(t_cur, rest_static, f"{rootname}{suffix}")

        def build_conds(k, acc):
            """product over dynamic dims -> [(cond, dyn_path_tail)]"""
            if k == len(dims):
                return [(acc, "")]
            idx, size = dims[k]
            iw = idx_width(size)
            out = []
            for ei in range(size):
                hit = Expr(kind="prim", op="eq", args=[
                    idx, Expr(kind="lit", value=ei, width=iw)])
                cc = hit if acc is None else Expr(kind="prim", op="and",
                                                  args=[acc, hit])
                for cc2, t2 in build_conds(k + 1, cc):
                    out.append((cc2, f"[{ei}]" + t2))
            return out
        for cond_full, dyn_tail in build_conds(0, None):
            t_at = t_cur
            for path, t, f in t_at.leaves(f"{suffix}{dyn_tail}{rest_static}"):
                if t.kind in ("uint", "sint") and t.width == 0:
                    continue
                if isinstance(decl, Wire) and f and path != f"{suffix}{dyn_tail}{rest_static}":
                    if for_invalidate:
                        continue
                    out.append(("rev", self.leaf(rootname, path, t), None,
                                f"{suffix}{dyn_tail}{rest_static}"))
                    continue  # wire-rooted flipped sub-leaf: reverse-flow
                lf = self.leaf(rootname, path, t)
                try:
                    kind = self._leaf_kind(decl, lf)
                except LowerError:
                    if for_invalidate:
                        continue
                    kind = "rev"
                out.append((kind, lf, cond_full,
                            f"{suffix}{dyn_tail}" + rest_static))
        return out

    def _decl_type(self, decl, rootname: str) -> FirType:
        if isinstance(decl, (Port, Wire, Reg)):
            return decl.type
        if isinstance(decl, Inst):
            return decl_t(decl, self.env)
        if isinstance(decl, MemPort):
            mem = self.env.decls[decl.mem]
            if not isinstance(mem, MemDecl):
                raise LowerError(f"mem port {rootname} on non-mem")
            return mem.type
        if isinstance(decl, MemDecl):
            raise LowerError("direct connect to a memory (use mport)")
        raise LowerError(f"unsupported LHS decl {type(decl).__name__}")

    def _leaf_kind(self, decl, lf: Leaf) -> str:
        if isinstance(decl, Reg):
            return "reg"
        if isinstance(decl, Inst):
            if not lf.is_input:
                raise LowerError(f"cannot drive instance output {lf.full()}")
            return "inst"
        if isinstance(decl, MemPort):
            return "memport"
        if isinstance(decl, Port) and lf.is_input:
            raise LowerError(f"cannot drive module input port {lf.full()}")
        if lf.is_clockish:
            return "clockish"
        return "plain"

    def _nav(self, t: FirType, path: str, root: str) -> FirType:
        cur = t
        for seg in _path_segments(path):
            if seg.startswith("."):
                name = seg[1:]
                if cur.kind != "bundle":
                    raise LowerError(f"navigate .{name} on {cur} at {root}{path}")
                for n, _fl, ft in cur.fields:
                    if n == name:
                        cur = ft
                        break
                else:
                    raise LowerError(f"no field {name} at {root}{path}")
            else:
                idx = int(seg[1:-1])
                if cur.kind != "vector" or idx >= cur.size:
                    raise LowerError(f"bad index {seg} at {root}{path}")
                cur = cur.elem
        return cur

    # ---- memories ----------------
    def _collect_mem(self, s: MemDecl) -> None:
        if s.depth > self.mem_reg_bank_cap:
            if self.stub_oversized_mems:
                self.stats["stubbed_mem"] = self.stats.get("stubbed_mem", 0) + 1
                self.note("stubbed_mem",
                          f"{self.mod.name}.{s.name} depth={s.depth}: reads "
                          f"tied 0, writes dropped (--stub-oversized-mems)")
                self.mems[s.name] = {"decl": s, "stub": True,
                                     "leaf_types": [], "depth": s.depth}
                return
            # map to a real pyc.byte_mem (byte-addressed depth, one op per
            # field); unmappable fields degrade to stubs at emission time
            self.stats["real_mem"] = self.stats.get("real_mem", 0) + 1
            self.note("real_mem",
                      f"{self.mod.name}.{s.name} depth={s.depth}: "
                      f"pyc.byte_mem mapping")
            self.mems[s.name] = {"decl": s, "real": True,
                                 "leaf_types": [(p, t) for p, t, _f in s.type.leaves()],
                                 "depth": s.depth}
            return
        self.mems[s.name] = {"decl": s,
                             "leaf_types": [(p, t) for p, t, _f in s.type.leaves()],
                             "depth": s.depth}

    # ---------------- naming ----------------
    def child_symbol(self, mod: Module) -> str:
        s = re.sub(r"[^A-Za-z0-9_]", "_", mod.name)
        if not re.match(r"^[A-Za-z_]", s):
            s = "m_" + s
        return s

    def _unique(self, name: str, used: set) -> str:
        n = name
        k = 2
        while n in used:
            n = f"{name}_{k}"
            k += 1
        used.add(n)
        return n

    def _arg_name(self, lf: Leaf) -> str:
        memo = self.__dict__.setdefault("_arg_name_memo", {})
        if lf.leaf_id in memo:
            return memo[lf.leaf_id]
        if lf.leaf_id == "rst":
            memo[lf.leaf_id] = "pyc_rst"
            return "pyc_rst"
        if lf.leaf_id == "clk":
            memo[lf.leaf_id] = "pyc_clk"
            return "pyc_clk"
        segs = []
        for seg in _path_segments(lf.path):
            if seg.startswith("."):
                raw = seg[1:]
                ok = re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", raw)
                segs.append(raw if ok else sanitize_seg(raw, self.fixmap))
            else:
                segs.append(seg)
        name = lf.root + ".".join(_name_join(segs))
        name = re.sub(r"[^A-Za-z0-9_.\[\]]", "_", name)
        # canonical port path: a segment must follow ']' with a dot
        name = re.sub(r"\](?=[A-Za-z_])", "].", name)
        name = self._unique(name, self.arg_names_used)
        memo[lf.leaf_id] = name
        return name

    # ---------------- pass B: emit ----------------
    def infer(self) -> None:
        """Pure inference: collect + width fixpoint.  No emission."""
        self.collect()
        self._infer_widths()

    def emit(self) -> str:
        if not hasattr(self, 'sig_args'):
            self.infer()
            self._emitted = False
        if getattr(self, '_emitted', False):
            return self._emit_cached
        self._emitted = True
        self._setup_flush_rst()
        siginfo = self._signature()
        self.lines.append(self._func_header(siginfo))
        self.rst_arg = self._arg_ssa(self.pyc_rst_leaf())
        self._emit_wires()
        self._emit_mems()
        self._emit_regs()
        self._emit_instances()
        self._emit_assigns()
        self._emit_return()
        self.lines.append("  }")
        header = self.lines[0]
        rest = self.lines[1:]
        consts = "".join(cl + "\n" for cl in self.const_lines)
        return header + "\n" + consts + "\n".join(rest) + "\n"

    def _primary_clock_leaf(self) -> "Leaf | None":
        return self.primary_clock_leaf or self.clock_leaf

    def _arg_ssa(self, lf: Leaf) -> str:
        try:
            return self.arg_ssa_map[lf.leaf_id]
        except (AttributeError, KeyError):
            # not a signature argument (e.g. a child-port leaf): fall back to
            # the module's primary clock/reset argument by leaf kind
            if lf.kind == "clock":
                pclk = self._primary_clock_leaf()
                if pclk is not None:
                    return self._arg_ssa(pclk)
                return self._arg_ssa(self.pyc_clk_leaf())
            if lf.leaf_id == "rst":
                return self.rst_arg
            return f"%a{lf.leaf_id}"

    def pyc_rst_leaf(self) -> Leaf:
        if not hasattr(self, "_pyc_rst"):
            lf = Leaf("pyc_rst", "", FirType(kind="reset", width=1), "rst")
            self._pyc_rst = lf
        return self._pyc_rst

    def pyc_clk_leaf(self) -> Leaf:
        """Never-toggling clock tie-off for modules without a clock port."""
        if not hasattr(self, "_pyc_clk"):
            lf = Leaf("pyc_clk", "", FirType(kind="clock", width=1), "clk")
            self._pyc_clk = lf
        return self._pyc_clk

    def _setup_flush_rst(self) -> None:
        """Bind the variant's i1 reset ports to the leaves selected at
        instantiation time (any reset-typed input leaf, bundle members too)."""
        if not self.flush_rst:
            return
        missing = [k for k in self.flush_rst_keys if k not in self.leaves]
        if missing:
            raise LowerError(
                f"{self.mod.name}: i1-reset variant leaves not found: "
                f"{', '.join(sorted(missing))}")
        self.flush_rst_leaves = {k: self.leaves[k] for k in self.flush_rst_keys}
        self._rescan_i1_outputs()

    def _rescan_i1_outputs(self) -> bool:
        """Refresh flush_rst_out_leaves; True when the set grew.

        A reset-typed OUTPUT whose driver is not a plain reset net is
        carried by i1 data (it traces back to one of the converted input
        leaves, possibly through wires/nodes).  There is no i1 -> !pyc.reset
        cast, so the output must be typed i1 as well; otherwise _emit_return
        would fall back to the pyc_rst tie-off and silently detach every
        consumer of this reset domain.  Whether an output is i1 depends on
        which child instances are variants, so the variant planner calls
        this again whenever one of them changes."""
        if not self.flush_rst:
            return False
        before = len(self.flush_rst_out_leaves)
        for p in self.mod.ports:
            for lf in self.port_leaves(p):
                if lf.is_input or lf.kind not in ("reset", "asyncreset"):
                    continue
                if not self._reset_leaf_net(lf):
                    self.flush_rst_out_leaves.add(lf.key())
        return len(self.flush_rst_out_leaves) != before

    def _is_i1_reset_leaf(self, lf: Leaf) -> bool:
        return (self.flush_rst
                and lf.kind in ("reset", "asyncreset")
                and (lf.key() in self.flush_rst_leaves
                     or lf.key() in self.flush_rst_out_leaves))

    def _sig_type(self, lf: Leaf) -> str:
        if self._is_i1_reset_leaf(lf):
            return "i1"
        return lf.pyctype()

    def _signature(self):
        args = []
        for p in self.mod.ports:
            for lf in self.port_leaves(p):
                if lf.is_input:
                    args.append(lf)
        args.append(self.pyc_clk_leaf())
        args.append(self.pyc_rst_leaf())
        self.sig_args = args
        self.arg_ssa_map = {lf.leaf_id: f"%arg{i}" for i, lf in enumerate(args)}
        sig_args = ", ".join(f"%arg{i}: {self._sig_type(lf)}" for i, lf in enumerate(args))
        results, rn = [], []
        for p in self.mod.ports:
            for lf in self.port_leaves(p):
                if not lf.is_input:
                    results.append(lf)
                    rn.append(self._arg_name(lf))
        self.sig_results = results
        if results:
            rts = ", ".join(self._sig_type(lf) for lf in results)
            if len(results) == 1:
                ret = f" -> {rts}"
            else:
                ret = f" -> ({rts})"
        else:
            ret = ""
        sig = f"func.func @{self.symbol}({sig_args}){ret}"
        return sig, results

    def interface(self) -> dict:
        """JSON-able port interface (after emit())."""
        def desc(lf):
            return {"name": self._arg_name(lf), "type": self._sig_type(lf),
                    "width": lf.width, "kind": lf.kind,
                    "clock": lf.kind == "clock", "reset": lf.kind in ("reset", "asyncreset"),
                    "tieoff": lf.leaf_id in ("clk", "rst")}
        return {"symbol": self.symbol, "module": self.mod.name,
                "inputs": [desc(lf) for lf in self.sig_args],
                "results": [desc(lf) for lf in self.sig_results]}

    def _func_header(self, siginfo) -> str:
        sig, results = siginfo
        rn = [self._arg_name(lf) for lf in results]
        names = [self._arg_name(lf) for lf in
                 [l for l in self.leaves.values() if l.is_input] + []]
        # arg_names must match signature order; rebuild from signature inputs
        args = []
        for p in self.mod.ports:
            for lf in self.port_leaves(p):
                if lf.is_input:
                    args.append(lf)
        args.append(self.pyc_clk_leaf())
        args.append(self.pyc_rst_leaf())
        argn = [self._arg_name(lf) for lf in args]
        metrics = ZERO_METRICS.replace('"', '\\"')
        q = chr(34)
        return (f"  {sig} attributes {{arg_names = [{', '.join(q + n + q for n in argn)}], "
                f"result_names = [{', '.join(q + n + q for n in rn)}], "
                f"pyc.kind = {q}module{q}, pyc.inline = {q}false{q}, "
                f"pyc.params = {q}{{}}{q}, pyc.base = {q}{self.symbol}{q}, "
                f"pyc.struct.metrics = {q}{metrics}{q}, "
                f"pyc.struct.collections = {q}[]{q}}} {{")

    # ---- wires ----------------
    def _emit_wires(self) -> None:
        for lf in self.leaves.values():
            if lf.kind in ("uint", "sint") and lf.width is not None and lf.width < 1:
                lf.width = 1  # hard coerce: no i-1 / i0 emission
                lf.is_zw = False
        for key, lf in list(self.leaves.items()):
            decl = self.env.decls.get(lf.root)
            if isinstance(decl, Wire) and not lf.is_clockish:
                ssa = self.tmp()
                self.lines.append(
                    f"  {ssa} = pyc.wire{self._probe_attr(lf)} : {lf.pyctype()}")
                self.wire_ssa[key] = ssa

    # ---- memories ----------------
    def _emit_mems(self) -> None:
        for mname, info in self.mems.items():
            if info.get("real"):
                continue  # byte_mem ops are emitted lazily (dependency order)
            depth = info["depth"]
            abits = idx_width(depth)
            banks = {}
            for p, t in info["leaf_types"]:
                entries = []
                for _i in range(depth):
                    nw, q = self.tmp(), self.tmp()
                    self.lines.append(f"  {nw} = pyc.wire : i{t.width}")
                    banks.setdefault(p, []).append((nw, q))
                info.setdefault("entry_w", {})[p] = t.width
            info["banks_todo"] = banks
            info["abits"] = abits
        # regs for all bank entries (after all wires so wire list is stable)
        for mname, info in self.mems.items():
            if info.get("real"):
                continue
            for p, entries in info["banks_todo"].items():
                w = info["entry_w"][p]
                for nw, q in entries:
                    self.lines.append(
                        f"  {q} = pyc.reg {self._clock_arg()}, {self.rst_arg}, "
                        f"{self._const(1, 1)}, {nw}, {self._const(0, w)} : i{w}")
            info["banks"] = info.pop("banks_todo")

    def _clock_arg(self) -> str:
        pclk = self._primary_clock_leaf()
        if pclk is None:
            self.stats["approx_clock"] += 1
            self.note("approx_clock",
                      f"{self.mod.name}: regs/mems without clock port -> "
                      f"pyc_clk tie-off")
            return self._arg_ssa(self.pyc_clk_leaf())
        return self._arg_ssa(pclk)

    # ---- regs ----------------
    def _emit_regs(self) -> None:
        for root, r in self.reg_info.items():
            for key, lf in self.leaves.items():
                if lf.root != root or lf.is_clockish or (lf.kind in ("uint", "sint") and lf.width is not None and lf.width < 1):
                    if lf.kind in ("uint", "sint") and lf.width is not None and lf.width < 1:
                        lf.width = 1
                        lf.is_zw = False
                    continue
                nw, q = self.tmp(), self.tmp()
                self.lines.append(f"  {nw} = pyc.wire : {lf.pyctype()}")
                clk = self._reg_clock(r, root)
                rst, init = self._reg_reset_init(r, lf)
                follow_next = init is None
                has_uncond = any(c is None for c, _v, _r in lf.drivers)
                if lf.drivers and not has_uncond:
                    # conditional-only register: enable = OR(driver conds)
                    # so the reg HOLDS its Q when no condition fires (FIRRTL
                    # hold semantics); a const-0 D base is then harmless
                    en = self.tmp()
                    self.lines.append(f"  {en} = pyc.wire : i1")
                    self.reg_en_wire[key] = en
                elif lf.drivers:
                    en = self._const(1, 1)
                else:
                    # no FIRRTL connect at all: the reg must hold its value
                    # forever (en=1 + undriven D would load const 0 -- e.g.
                    # CSRFile reg_misa losing its reset value after cycle 0)
                    en = self._const(0, 1)
                init_wire = None
                if follow_next:
                    if en == self._const(1, 1):
                        init = nw
                    else:
                        init = init_wire = self.tmp()
                        self.lines.append(
                            f"  {init} = pyc.wire : {lf.pyctype()}")
                if key in self.flush_reg_keys:
                    # i1-reset variant: en must also fire on the flush.
                    # Keep the un-flushed enable (const or its own wire) and
                    # OR the flush in via a separate wire assigned later, so
                    # a conditional-driver enable wire still gets its
                    # ordinary assignment in _emit_assigns.
                    enw = self.tmp()
                    self.lines.append(f"  {enw} = pyc.wire : i1")
                    self.flush_en_base[key] = en
                    self.flush_en_extra[key] = enw
                    en = enw
                self.lines.append(
                    f"  {q} = pyc.reg {clk}, {rst}, {en}, {nw}, "
                    f"{init}{self._probe_attr(lf)} : {lf.pyctype()}")
                if init_wire is not None:
                    mx = self.tmp()
                    t = lf.pyctype()
                    self.lines.append(
                        f"  {mx} = pyc.mux {en}, {nw}, {q} : i1, {t}, {t} -> {t}")
                    self.lines.append(f"  pyc.assign {init_wire}, {mx} : {t}")
                self.reg_ssa[key] = q
                self.reg_next_wire[key] = nw

    def _const_of(self, ssa, depth: int = 8):
        """(value, width) of `ssa` after following wire hops, else None."""
        while ssa is not None and ssa not in self.const_val and depth > 0:
            ssa = self.wire_val.get(ssa)
            depth -= 1
        return self.const_val.get(ssa)

    def _const0_ssa(self, ssa, width: int, depth: int = 8) -> bool:
        """`ssa` denotes constant 0 of `width`, directly or through a short
        chain of wires whose assigned value is constant 0."""
        width = max(width, 1)
        while ssa is not None and ssa not in self.const_val and depth > 0:
            ssa = self.wire_val.get(ssa)
            depth -= 1
        return self.const_val.get(ssa) == (0, width)

    def _reg_clock(self, r: Reg, root: str) -> str:
        kind, tlf = self._resolve_clock_expr_raw(r.clock, "", set())
        if kind == "const0":
            return self._arg_ssa(self.pyc_clk_leaf())
        if kind == "leaf" and tlf is not None:
            tlf = self.clock_canon.get(tlf.key(), tlf)
            # If the module has a primary scalar clock port and r.clock
            # resolved to a DIFFERENT unconnected top-level clock port
            # (e.g. standalone CSRFile's io.ungated_clock), keep the primary
            # clock approximation so single-clock pycc/eqcheck stays valid.
            if self.clock_leaf is not None and tlf.key() != self.clock_leaf.key():
                self.stats["approx_clock"] += 1
                self.note("approx_clock",
                          f"{self.mod.name}.{root}: clock expr {r.clock} -> primary clock")
                return self._arg_ssa(self.clock_leaf)
            return self._arg_ssa(tlf)
        clk = self._primary_clock_leaf()
        if clk is None:
            self.stats["approx_clock"] += 1
            self.note("approx_clock",
                      f"{self.mod.name}.{root}: no clock port -> pyc_clk tie-off")
            return self._arg_ssa(self.pyc_clk_leaf())
        self.stats["approx_clock"] += 1
        self.note("approx_clock",
                  f"{self.mod.name}.{root}: clock expr {r.clock} -> primary clock")
        return self._arg_ssa(clk)

    def _reg_reset_init(self, r: Reg, lf: Leaf) -> tuple:
        if r.reset is None or (r.reset.kind == "lit" and r.reset.value == 0):
            # Never resets: init=None makes _emit_regs track `en ? next : q`
            # while pyc_rst is asserted; a conditional bare reg that never
            # reads reset keeps init 0 (the hold mux is a polled comb op).
            self.stats["unreset_reg"] = self.stats.get("unreset_reg", 0) + 1
            unconditional = any(c is None for c, _v, _r in lf.drivers)
            if (unconditional or r.reset is not None
                    or any(self._reads_reset(v) or self._reads_reset(c)
                           for c, v, _r in lf.drivers)):
                return self.rst_arg, None
            return self.rst_arg, self._const(0, lf.width)
        rs = self.reset_leaf
        if self.flush_rst:
            net = self._reset_net_ssa(r.reset)
            if net is not None:
                return net, self._resolve_init(r.init, lf)
            # i1 variant: fold the flush into D/EN; the primitive rst arg
            # only carries the enclosing design reset
            init = self._resolve_init(r.init, lf)
            key = lf.key()
            self.flush_reg_keys.add(key)
            self.flush_reg_init[key] = init
            self.flush_reg_reset[key] = r.reset
            self.stats["flush_rst_reg"] = self.stats.get("flush_rst_reg", 0) + 1
            return self.rst_arg, init
        if rs is None:
            self.stats["approx_reset"] += 1
            self.note("approx_reset",
                      f"{self.mod.name}.{lf.root}: no reset port -> pyc_rst tie-off")
            return self.rst_arg, self._resolve_init(r.init, lf)
        if r.reset.kind == "ref" and r.reset.name == rs.root:
            rst = self._arg_ssa(rs)
        else:
            rst = self._reset_net_ssa(r.reset)
            if rst is None:
                self.stats["approx_reset"] += 1
                self.note("approx_reset",
                          f"{self.mod.name}.{lf.root}: reset expr {r.reset} "
                          f"-> primary reset")
                rst = self._arg_ssa(rs)
        return rst, self._resolve_init(r.init, lf)

    def _reads_reset(self, e: Expr, depth: int = 0, seen: set | None = None) -> bool:
        """True if `e` (or a node it names) consumes a reset-typed signal."""
        if e is None or depth > 16:
            return False
        try:
            if expr_type(e, self.env).kind in ("reset", "asyncreset"):
                return True
        except LowerError:
            pass
        if e.kind == "ref":
            decl = self.env.decls.get(e.name)
            if isinstance(decl, Node) and e.name not in (seen or set()):
                return self._reads_reset(decl.expr, depth + 1, (seen or set()) | {e.name})
            return False
        return any(self._reads_reset(x, depth + 1, seen)
                   for x in [e.base, e.index, *e.args] if x is not None)

    def _resolve_init(self, e, lf: Leaf) -> str:
        if e is None:
            return self._const(0, lf.width)
        try:
            tval = expr_type(e, self.env)
            rel = lf.path if (tval.kind in ("bundle", "vector")) else ""
        except LowerError:
            rel = lf.path
        try:
            ssa, w, sg = self._resolve_value(e, lf.width, lf.signed(), rel)
        except LowerError:
            # FIRRTL 1.x `reset => (rst, self_or_prior_reg)` init exprs may
            # reference registers whose SSA is not emitted yet (including
            # the reg being initialized) -- a reset-to-own/prior value has
            # no meaningful hardware init; use constant 0
            return self._const(0, max(lf.width, 1))
        ssa, w, _ = self._extend(ssa, w, sg, lf.width, lf.signed())
        return ssa

    # ---- instances ----------------
    def _emit_instances(self) -> None:
        # TWO-PHASE emission for circular instance dependencies:
        # Phase 1: pre-allocate output SSA names for ALL instances
        # Phase 2: emit instances in an order that puts "providers" first
        #          (instances whose outputs are referenced by others);
        #          backward references fall back to constant 0 (the wire
        #          will be driven later by the deferred connect pass)
        inst_names = list(self.inst_info.keys())

        # Wire-breaking single-pass handles all cases
        self._emit_instances_single_pass()
        return

        # Phase 1: pre-allocate output SSAs
        for iname in inst_names:
            info = self.inst_info[iname]
            ins, outs = info["in"], info["out"]
            if info["module"].ext:
                self.stats["extmod_inst"] += 1
                for lf in outs:
                    if lf.is_clockish:
                        src = next((x for x in ins if x.is_clockish), None)
                        if src is not None:
                            self.stub_ssa[lf.key()] = self._clockish_value(src)
                            continue
                    dflt = info["module"].params.get("DEFAULT", "0")
                    try:
                        v = int(dflt)
                    except ValueError:
                        v = 0
                    v &= (1 << max(lf.width, 1)) - 1
                    self.stub_ssa[lf.key()] = self._const(v, max(lf.width, 1))
                continue
            if outs:
                reslist = [self.tmp() for _ in outs]
                for lf, ssa in zip(outs, reslist):
                    self.inst_out_ssa[(lf.root, lf.path)] = ssa

        # Compute emission order: providers first (more dependents = earlier)
        dep_count = {n: 0 for n in inst_names}
        for n, info in self.inst_info.items():
            if info["module"].ext:
                continue
            for lf in info["in"]:
                for _c, v, _r in lf.drivers:
                    if v is None:
                        continue
                    cur = v
                    while cur is not None and cur.kind in ("subfield", "subindex", "subaccess"):
                        cur = cur.base
                    if cur is not None and cur.kind == "ref" \
                            and cur.name in self.inst_info and cur.name != n:
                        dep_count[cur.name] += 1

        ordered = sorted(inst_names, key=lambda n: -dep_count[n])

        # Phase 2: emit in provider-first order
        emitted = set()
        for iname in ordered:
            info = self.inst_info[iname]
            if info["module"].ext:
                continue
            ins, outs = info["in"], info["out"]
            argvals = []
            for lf in ins:
                if lf.key() in self.inst_i1_reset:
                    ssa, _w, _sg = self._fold_pairs(lf.drivers, 1, False)
                    argvals.append(ssa)
                elif lf.is_clockish:
                    argvals.append(self._clockish_value(lf))
                else:
                    # Check if driver references a not-yet-emitted instance
                    needs_defer = False
                    for _c, v, _r in lf.drivers:
                        if v is None:
                            continue
                        cur = v
                        while cur is not None and cur.kind in ("subfield", "subindex", "subaccess"):
                            cur = cur.base
                        if cur is not None and cur.kind == "ref" \
                                and cur.name in self.inst_info \
                                and cur.name not in emitted \
                                and not self.inst_info[cur.name]["module"].ext:
                            needs_defer = True
                            break
                    if needs_defer:
                        # Backward reference: use constant 0 for now
                        # (the connect pass will re-drive this input)
                        argvals.append(self._const(0, max(lf.width, 1)))
                    else:
                        ssa, w, sg = self._fold_driver(lf.drivers, lf, lf.path)
                        ssa, w, _s2 = self._extend(ssa, w, sg, lf.width, lf.signed())
                        argvals.append(ssa)
            _pclk0 = self._primary_clock_leaf()
            pclk = self._arg_ssa(_pclk0 if _pclk0 is not None
                                 else self.pyc_clk_leaf())
            argvals = argvals + [pclk, self.rst_arg]
            args = ", ".join(argvals)
            base_tys = ", ".join(
                "i1" if lf.key() in self.inst_i1_reset else lf.pyctype()
                for lf in ins)
            tys_in = (base_tys + ", " if base_tys else "") + \
                "!pyc.clock, !pyc.reset"
            iname_u = self._unique(self._inst_name(iname), self.inst_names_used)
            vk = self.inst_variant.get(iname)
            sym = (self._variant_symbol(info, vk)
                   if vk else info["symbol"])
            callee = f'{{callee = @{sym}, name = "{iname_u}"}}'

            if outs:
                reslist = [self.inst_out_ssa[(lf.root, lf.path)] for lf in outs]
                res_tys = ", ".join(lf.pyctype() for lf in outs)
                if len(outs) == 1:
                    ty = f" : ({tys_in}) -> {res_tys}"
                else:
                    ty = f" : ({tys_in}) -> ({res_tys})"
                self.lines.append(
                    f"  {', '.join(reslist)} = pyc.instance {args} {callee}{ty}")
            else:
                self.lines.append(
                    f"  pyc.instance {args} {callee} : ({tys_in}) -> ()")
            emitted.add(iname)

    def _prewire_instance_output(self, lf: Leaf) -> str:
        """Wire an instance output that is read before its instance emits.

        The wire is created at the first use site so it dominates every
        reader; when the instance emits it gets assigned from the result.
        """
        ssa = self.tmp()
        self.lines.append(f"  {ssa} = pyc.wire : i{max(lf.width, 1)}")
        self.inst_out_ssa[(lf.root, lf.path)] = ssa
        self._wire_pending[(lf.root, lf.path)] = ssa
        return ssa

    def _inst_leaf_ssa(self, root: str, path: str) -> "str | None":
        """SSA for an instance output leaf, creating its wire on demand.

        Returns None for stubbed ext-module outputs and for paths that are
        not instance outputs.
        """
        ssa = self.inst_out_ssa.get((root, path))
        if ssa is not None:
            return ssa
        info = self.inst_info.get(root)
        if info is None or self._ext_stubbed(info["module"]):
            return None
        for lf in info["out"]:
            if lf.path != path:
                continue
            if lf.is_clockish and not self._inst_out_is_i1(root, path):
                # A genuine !pyc.clock/!pyc.reset output cannot be carried by
                # an iN wire; leave it to _clockish_value (instance-output
                # branch once the provider has emitted).
                continue
            return self._prewire_instance_output(lf)
        return None

    def _inst_out_is_i1(self, root: str, path: str) -> bool:
        """True when a callee variant returns this reset-typed output as i1
        data (flush_rst_out_leaves), so it is an ordinary data net in the
        parent and may be forwarded through a pyc.wire like any other."""
        return path in self.variant_i1_outs.get(root, ())

    def _ext_stubbed(self, mod) -> bool:
        return (mod.ext and self.stub_extmodules
                and mod.name not in self.keep_ext
                and _ext_symbol(mod) not in self.keep_ext)

    def _ext_kept(self, mod) -> bool:
        return mod.ext and not self._ext_stubbed(mod)

    def _emit_instances_single_pass(self) -> None:
        """Emit instances in dependency order and publish their outputs.

        A consumer's input cone is folded after its provider emitted, so it
        reads the callee's result SSA directly.  Outputs read earlier (reg
        init/next folds) or across a dependency cycle get a wire from
        _prewire_instance_output, assigned right after the instance op.
        """
        order = self._inst_dep_order()

        for iname in order:
            info = self.inst_info[iname]
            ins, outs = info["in"], info["out"]
            if info["module"].ext and self._ext_stubbed(info["module"]):
                self.stats["extmod_inst"] += 1
                for lf in outs:
                    if lf.is_clockish:
                        src = next((x for x in ins if x.is_clockish), None)
                        if src is not None:
                            self.stub_ssa[lf.key()] = self._clockish_value(src)
                            continue
                    dflt = info["module"].params.get("DEFAULT", "0")
                    try:
                        v = int(dflt)
                    except ValueError:
                        v = 0
                    v &= (1 << max(lf.width, 1)) - 1
                    self.stub_ssa[lf.key()] = self._const(v, max(lf.width, 1))
                continue
            if info["module"].ext:
                self.stats["extmod_inst"] += 1
                argvals = []
                for lf in ins:
                    if lf.is_clockish:
                        argvals.append(self._clockish_value(lf))
                    else:
                        ssa, w, sg = self._fold_driver(lf.drivers, lf, lf.path)
                        ssa, _w2, _sg2 = self._extend(ssa, w, sg, lf.width,
                                                      lf.signed())
                        argvals.append(ssa)
                args = ", ".join(argvals)
                tys_in = ", ".join(lf.pyctype() for lf in ins)
                iname_u = self._unique(self._inst_name(iname),
                                       self.inst_names_used)
                sym = info["symbol"]
                callee = f'{{callee = @{sym}, name = "{iname_u}"}}'
                if outs:
                    reslist = [self.tmp() for _ in outs]
                    res_tys = ", ".join(lf.pyctype() for lf in outs)
                    ty = (f" : ({tys_in}) -> {res_tys}" if len(outs) == 1
                          else f" : ({tys_in}) -> ({res_tys})")
                    self.lines.append(
                        f"  {', '.join(reslist)} = pyc.instance {args} "
                        f"{callee}{ty}")
                    for lf, ssa_val in zip(outs, reslist):
                        wssa = self._wire_pending.pop((lf.root, lf.path), None)
                        if wssa is not None:
                            self.lines.append(
                                f"  pyc.assign {wssa}, {ssa_val} : i{max(lf.width, 1)}")
                        self.inst_out_ssa[(lf.root, lf.path)] = ssa_val
                else:
                    self.lines.append(
                        f"  pyc.instance {args} {callee} : ({tys_in}) -> ()")
                continue
            argvals = []
            for lf in ins:
                if lf.key() in self.inst_i1_reset:
                    # i1-reset variant: child reset port is active-high data
                    ssa, _w, _sg = self._fold_pairs(lf.drivers, 1, False)
                    argvals.append(ssa)
                elif lf.is_clockish:
                    argvals.append(self._clockish_value(lf))
                else:
                    if not lf.drivers:
                        # No connect ever reached this instance input, so the
                        # edge is silently tied to 0 below.  Surface it: an
                        # undriven instance input means a FIRRTL connect was
                        # dropped, which turns real hardware into a constant.
                        self.stats["undriven_inst_input"] = self.stats.get(
                            "undriven_inst_input", 0) + 1
                        self.note("undriven_inst_input",
                                  f"{self.mod.name}.{iname}{lf.path} "
                                  f"({lf.width}b)")
                    ssa, w, sg = self._fold_driver(lf.drivers, lf, lf.path)
                    ssa, w, _s2 = self._extend(ssa, w, sg, lf.width, lf.signed())
                    argvals.append(ssa)
            # Implicit trailing pyc_clk/pyc_rst arguments.  A module whose only
            # input clock lives inside a bundle (ClockSinkDomain.auto.clock_in,
            # SystemBus, FixedClockBroadcast) has clock_leaf == None, and the
            # old code then handed the never-toggling pyc_clk tie-off to every
            # child -- dead logic.  _primary_clock_leaf() also knows the
            # bundle clock that the clock-domain pass proved to be the
            # module's single root clock.
            _pclk = self._primary_clock_leaf()
            pclk = self._arg_ssa(_pclk if _pclk is not None
                                 else self.pyc_clk_leaf())
            argvals = argvals + [pclk, self.rst_arg]
            args = ", ".join(argvals)
            tys_in = ", ".join(
                ["i1" if lf.key() in self.inst_i1_reset else lf.pyctype()
                 for lf in ins] + ["!pyc.clock", "!pyc.reset"])
            iname_u = self._unique(self._inst_name(iname), self.inst_names_used)
            vk = self.inst_variant.get(iname)
            sym = (self._variant_symbol(info, vk)
                   if vk else info["symbol"])
            callee = f'{{callee = @{sym}, name = "{iname_u}"}}'
            if outs:
                reslist = [self.tmp() for _ in outs]
                # Result types must agree with what the callee actually
                # returns.  The planner's variant_i1_outs snapshot can be
                # stale (a child's i1 outputs may have grown in a later
                # fix-point round), so ask the callee variant itself.
                i1_outs = set(self.variant_i1_outs.get(iname, ()))
                callee_v = self.variant_lowers.get(
                    (info["module"].name, vk)) if vk else None
                if callee_v is not None and callee_v.flush_rst_out_leaves:
                    i1_outs |= {lf.path for lf in outs
                                if lf.path[1:] in callee_v.flush_rst_out_leaves}
                res_tys = ", ".join(
                    "i1" if lf.path in i1_outs else lf.pyctype()
                    for lf in outs)
                if len(outs) == 1:
                    ty = f" : ({tys_in}) -> {res_tys}"
                else:
                    ty = f" : ({tys_in}) -> ({res_tys})"
                self.lines.append(
                    f"  {', '.join(reslist)} = pyc.instance {args} {callee}{ty}")
                for lf, ssa in zip(outs, reslist):
                    # Publish into the wire first if an earlier fold already
                    # read this output; later readers use the result itself.
                    wssa = self._wire_pending.pop((lf.root, lf.path), None)
                    if wssa is not None:
                        self.lines.append(
                            f"  pyc.assign {wssa}, {ssa} : i{max(lf.width, 1)}")
                    self.inst_out_ssa[(lf.root, lf.path)] = ssa
            else:
                self.lines.append(
                    f"  pyc.instance {args} {callee} : ({tys_in}) -> ()")

    # Identifiers that clash with Verilog-2001/2005 keywords: pycc passes
    # pyc.instance names straight into the emitted Verilog as instance
    # names, so e.g. FIRRTL's `inst reg of AsyncResetRegVec` would produce
    # the illegal `reg reg (...)`.
    _VERILOG_KEYWORDS = frozenset({
        "always", "and", "assign", "automatic", "begin", "buf", "bufif0",
        "bufif1", "case", "casex", "casez", "cell", "cmos", "config",
        "deassign", "default", "defparam", "design", "disable", "edge",
        "else", "end", "endcase", "endconfig", "endfunction", "endgenerate",
        "endmodule", "endprimitive", "endspecify", "endtable", "endtask",
        "event", "for", "force", "forever", "fork", "function", "generate",
        "genvar", "highz0", "highz1", "if", "ifnone", "incdir", "include",
        "initial", "inout", "input", "instance", "integer", "join", "large",
        "liblist", "library", "localparam", "macromodule", "medium", "module",
        "nand", "negedge", "nmos", "nor", "noshowcancelled", "not", "notif0",
        "notif1", "or", "output", "parameter", "pmos", "posedge", "primitive",
        "pull0", "pull1", "pulldown", "pullup", "pulsestyle_onevent",
        "pulsestyle_ondetect", "rcmos", "real", "realtime", "reg", "release",
        "repeat", "rnmos", "rpmos", "rtran", "rtranif0", "rtranif1",
        "scalared", "showcancelled", "signed", "small", "specify", "specparam",
        "strong0", "strong1", "supply0", "supply1", "table", "task", "time",
        "tran", "tranif0", "tranif1", "tri", "tri0", "tri1", "triand",
        "trior", "trireg", "unsigned", "use", "vectored", "wait", "wand",
        "weak0", "weak1", "while", "wire", "wor", "xnor", "xor",
    })

    def _variant_symbol(self, info: dict, keys) -> str:
        return self.variant_symbols.get((info["module"].name, keys),
                                        info["symbol"])

    def _inst_variant_keys(self, info: dict) -> "frozenset":
        """Reset input leaves of the instance that carry real i1 data; the
        child needs a variant with exactly those leaves converted."""
        keys = set()
        for lf in info["in"]:
            if lf.kind not in ("reset", "asyncreset") or not lf.drivers:
                continue
            if self._reset_leaf_net(lf):
                continue
            keys.add(lf.path[1:])   # child-side leaf key (root + path)
        return frozenset(keys)

    def _inst_dep_order(self) -> list:
        """Topological order of instance names by inst->inst output
        dependencies: an instance whose input leaf drivers reference another
        instance's output leaf must come AFTER that instance."""
        names = list(self.inst_info.keys())
        # Build dependency graph: name -> set of names it depends on
        deps = {n: set() for n in names}
        inst_roots = set(self.inst_info.keys())

        def add_root_deps(e, acc):
            """Collect instance names referenced by expr e, expanding node
            definitions (a node's expr may itself reference instances -- the
            single-level chain peel missed this, so `q.io.enq.valid <= n1`
            with `n1 = or(p.io.resp.valid, 0)` recorded no dependency and
            the consumer still emitted before its provider)."""
            stack = [e]
            seen = set()
            while stack:
                cur = stack.pop()
                if cur is None or id(cur) in seen:
                    continue
                seen.add(id(cur))
                if cur.kind == "ref":
                    if cur.name in inst_roots and cur.name != n:
                        acc.add(cur.name)
                    d = self.env.decls.get(cur.name)
                    if isinstance(d, Node):
                        stack.append(d.expr)
                elif cur.kind in ("subfield", "subindex"):
                    stack.append(cur.base)
                elif cur.kind == "subaccess":
                    stack.append(cur.base)
                    stack.append(cur.index)
                elif cur.kind == "prim":
                    stack.extend(cur.args)

        for n, info in self.inst_info.items():
            for lf in info["in"]:
                for _c, v, _r in lf.drivers:
                    if v is None:
                        continue
                    add_root_deps(v, deps[n])

        # A clock/reset net reaches an instance through plain wires (Diplomacy
        # childReset <- clockSinkNodeIn.reset <- fixedClockNode.anon_out), and
        # the leaf-level scan above only sees the first hop (`childReset`), so
        # the broadcast instance that actually drives the net is not recorded
        # as a provider.  It then emits after its consumers, inst_out_ssa is
        # still empty when they resolve the net, and _clockish_value falls back
        # to the pyc_rst tie-off -- silently detaching that reset domain.  Walk
        # each instance's clock/reset input leaves through their wire drivers
        # down to the instance outputs behind them.
        for n, info in self.inst_info.items():
            for lf in info["in"]:
                if not lf.is_clockish:
                    continue
                wl = lf
                wseen = set()
                for _hop in range(32):
                    ds = wl.drivers
                    prov = rel = None
                    for _c, v, r in reversed(ds):
                        if v is None:
                            continue
                        prov, rel = v, r
                        break
                    if prov is None:
                        break
                    peeled = self._peel_ref(prov)
                    if peeled is None:
                        break
                    root, path = peeled
                    path += rel or ""      # whole-bundle connect carries the leaf in rel
                    if root in inst_roots and root != n:
                        deps[n].add(root)
                        break
                    if root in wseen or not isinstance(
                            self.env.decls.get(root), (Wire, Inst)):
                        break
                    wseen.add(root)
                    nxt = self._leaf_at(root, path)
                    if nxt is None or not nxt.is_clockish:
                        break
                    wl = nxt

        # Kahn topological sort
        from collections import deque
        indeg = {n: len(d) for n, d in deps.items()}
        queue = deque(n for n in names if indeg[n] == 0)
        result = []
        while queue:
            n = queue.popleft()
            result.append(n)
            for m2 in names:
                if n in deps[m2]:
                    indeg[m2] -= 1
                    if indeg[m2] == 0:
                        queue.append(m2)
        # Cycle fallback: append remaining in original order
        remaining = [n for n in names if n not in result]
        result.extend(remaining)
        return result

    def _inst_name(self, iname: str) -> str:
        n = re.sub(r"[^A-Za-z0-9_]", "_", iname)
        if not re.match(r"^[A-Za-z_]", n):
            n = "i_" + n
        if n.lower() in self._VERILOG_KEYWORDS:
            n += "_i"
        return n

    # ---- assigns ----------------
    def _wire_dep_order(self, keys) -> list:
        """Topologically order wire-leaf keys by wire->wire dependencies so a
        wire whose driver cone reads another wire is folded (its cone ops
        emitted) after that wire's pyc.assign.  Leaf-registration order does
        not respect producer order: a whole-bundle connect registers drivers
        for every field at the bundle connect's position, so consumers can
        otherwise precede producers in the emitted IR.  pycc evaluates
        leaf-module combs in IR order when fuse-comb clusters form dependency
        cycles, so consumer-before-producer line order samples stale wire
        cells (DecodeUnit: uop.* imm cone read cs.imm_sel before the PLA
        wrote it).  Values are order-independent (each leaf folds its own
        full driver list); only line order changes.  Cycles fall back to
        registration order for the remaining nodes."""
        keyset = set(keys)
        keys_by_root = {}
        for k in keys:
            keys_by_root.setdefault(self.leaves[k].root, []).append(k)

        def refs_of_expr(e, out, seen):
            if e is None or e.kind == "lit":
                return
            if e.kind == "subaccess":
                refs_of_expr(e.base, out, seen)
                refs_of_expr(e.index, out, seen)
                return
            if e.kind in ("subfield", "subindex", "ref"):
                # static chain: peel to (root, path); a leaf ref depends on
                # exactly the keys under that path (not the whole root, which
                # would create false same-root cycles).
                try:
                    root, path = self._peel_static(e)
                except LowerError:
                    root, path = e.name, ""
                if root in keys_by_root:
                    if path:
                        pre = root + path
                        out.update(k for k in keys_by_root[root]
                                   if k == pre or k.startswith(pre + ".")
                                   or k.startswith(pre + "["))
                    else:
                        out.update(keys_by_root[root])
                d = self.env.decls.get(root)
                if isinstance(d, Node) and root not in seen:
                    seen.add(root)
                    cache = getattr(self, "_noderefs_cache", None)
                    if cache is None:
                        cache = self._noderefs_cache = {}
                    hit = cache.get(root)
                    if hit is None:
                        sub: set = set()
                        refs_of_expr(d.expr, sub, set())
                        hit = cache[root] = sub
                    out.update(hit)
                return
            for a in e.args:
                refs_of_expr(a, out, seen)

        deps = {}
        for k in keys:
            lf = self.leaves[k]
            out: set = set()
            for cond, val, _rel in lf.drivers:
                refs_of_expr(cond, out, set())
                refs_of_expr(val, out, set())
            deps[k] = (out & keyset) - {k}

        indeg = {k: len(deps[k]) for k in keys}
        rdeps: dict = {}
        for k, ds in deps.items():
            for d in ds:
                rdeps.setdefault(d, []).append(k)
        ready = [k for k in keys if indeg[k] == 0]
        order: list = []
        while ready:
            k = ready.pop(0)
            order.append(k)
            for c in rdeps.get(k, ()):
                indeg[c] -= 1
                if indeg[c] == 0:
                    ready.append(c)
        if len(order) != len(keys):    # cycle: append rest in reg order
            done = set(order)
            order.extend(k for k in keys if k not in done)
        return order

    def _emit_assigns(self) -> None:
        wire_keys = [
            key for key, lf in list(self.leaves.items())
            if isinstance(self.env.decls.get(lf.root), Wire)
            and not lf.is_clockish]
        # the dependency-ordered emission targets leaf-style modules (pycc
        # evaluates their combs in IR order); on giant hierarchical modules
        # the full driver-expression walk is too slow, and their comb
        # partitioning differs anyway -- keep registration order there
        if len(wire_keys) <= 4000:
            wire_keys = self._wire_dep_order(wire_keys)
        for key in wire_keys:
            lf = self.leaves[key]
            ssa, _w, _s = self._fold_driver(lf.drivers, lf)
            self.lines.append(
                f"  pyc.assign {self.wire_ssa[key]}, {ssa} : {lf.pyctype()}")
        for key, nw in self.reg_next_wire.items():
            lf = self.leaves[key]
            # A conditional driver's implicit else holds the current value.
            base = self.reg_ssa.get(key)
            ssa, _w, _s = self._fold_driver(lf.drivers, lf, base=base)
            if key in self.flush_reg_keys:
                # i1-reset variant: reset beats data, so select init
                fl = self._flush_signal(key)
                m = self.tmp()
                self.lines.append(
                    f"  {m} = pyc.mux {fl}, {self.flush_reg_init[key]}, {ssa} : "
                    f"i1, {lf.pyctype()}, {lf.pyctype()} -> {lf.pyctype()}")
                ssa = m
            self.lines.append(f"  pyc.assign {nw}, {ssa} : {lf.pyctype()}")
        for key, enw in self.reg_en_wire.items():
            lf = self.leaves[key]
            en = None
            for c, _v, _r in lf.drivers:
                if c is None:
                    continue
                cs, cw, cs_ = self._resolve_value(c, 1, False)
                cs, cw, _ = self._extend(cs, cw, cs_, 1, False)
                if en is None:
                    en = cs
                else:
                    o = self.tmp()
                    self.lines.append(f"  {o} = pyc.or {en}, {cs} : i1, i1 -> i1")
                    en = o
            if en is None:
                en = self._const(1, 1)
            self.lines.append(f"  pyc.assign {enw}, {en} : i1")
        for key, enw in self.flush_en_extra.items():
            fl = self._flush_signal(key)
            o = self.tmp()
            self.lines.append(
                f"  {o} = pyc.or {self.flush_en_base[key]}, {fl} : i1, i1 -> i1")
            self.lines.append(f"  pyc.assign {enw}, {o} : i1")
        self._emit_mem_writes()

    def _emit_mem_writes(self) -> None:
        for mname, info in self.mems.items():
            if info.get("stub"):
                self.memport_info.update({k: v for k, v in
                                          self.memport_info.items()
                                          if v["decl"].mem != mname})
        wports_by_mem: dict = {}
        for pname, pinfo in self.memport_info.items():
            if pinfo["writes"]:
                wports_by_mem.setdefault(pinfo["decl"].mem, []).append((pname, pinfo))
        for mname, info in self.mems.items():
            if info.get("real"):
                self._real_mem_ensure_all(info)
                continue
            wports = wports_by_mem.get(mname, [])
            for p, entries in info["banks"].items():
                w = info["entry_w"][p]
                for i, (nw, q) in enumerate(entries):
                    acc = q
                    for pname, pinfo in wports:
                        if not any(path == p for _c, path, _v, _r in pinfo["writes"]):
                            continue  # a port that does not write this leaf keeps it
                        en, addr = self._memport_en_addr(pname, pinfo)
                        data = self._memport_data(pinfo, p, w, acc)
                        hit = self._addr_en_hit(addr, en, i, info["depth"])
                        acc = self._emit_mux(hit, data, acc, w)
                    self.lines.append(f"  pyc.assign {nw}, {acc} : i{w}")

    def _memport_en_addr(self, pname: str, pinfo: dict) -> tuple:
        decl = pinfo["decl"]
        cond = pinfo["cond"]
        en = self._const(1, 1) if cond is None else self._resolve_cond(cond)
        abits = idx_width(self.mems[decl.mem]["depth"])
        addr, _w, _s = self._resolve_value(decl.index, abits, False)
        return en, addr

    def _gate_read(self, ssa: str, pinfo: dict, w: int) -> str:
        """Read data of a `read` port: 0 in the cycles that follow a disabled one."""
        q_en = pinfo.get("en_q")
        if q_en is None:  # `infer` port: asynchronous read, always defined
            return ssa
        return self._emit_mux(q_en, ssa, self._const(0, w), w)

    def _addr_en_hit(self, addr: str, en: str, i: int, depth: int) -> str:
        abits = idx_width(depth)
        ci = self._const(i, abits)
        eq = self.tmp()
        self.lines.append(f"  {eq} = pyc.eq {addr}, {ci} : i{abits}, i{abits} -> i1")
        hit = self.tmp()
        self.lines.append(f"  {hit} = pyc.and {en}, {eq} : i1, i1 -> i1")
        return hit

    def _memport_data(self, pinfo: dict, field: str, w: int, base=None) -> str:
        vals = [(c, v, r) for (c, path, v, r) in pinfo["writes"] if path == field]
        if not vals:
            return self._const(0, w)
        ssa, _w, _s = self._fold_pairs(vals, w, False, base)
        return ssa

    # ---- real memories (pyc.async_mem_nm) ----
    # pyc.async_mem_nm replaced pyc.byte_mem (removed upstream in 4cf5d0f):
    # byte-addressed, combinational read, synchronous write, N read ports x
    # M write ports in ONE op.  Contract (PYCOps.cpp AsyncMemNMOp::verify and
    # runtime/cpp/pyc_async_mem.hpp):
    #   operands  rens[R], raddrs[R], wvalids[W], waddrs[W], wdatas[W],
    #             wstrbs[W], clk          -- clk LAST, and there is NO reset
    #   attrs     depth (BYTES), rd_ports = R, wr_ports = W,
    #             operandSegmentSizes = [R, R, W, W, W, W, 1]
    #   R in 1..64 (a field with no reader needs a dummy read port),
    #   W >= 1, all addresses one type, data width a multiple of 8 and
    #   wstrb width == data_width / 8 exactly.
    # Semantics that drive this lowering: a read port returns
    # `ren ? mem[raddr] : 0` (so ren is tied ON: a FIRRTL read has no
    # enable), reads observe the pre-edge array, and when two write ports hit
    # the same address the HIGHER port index wins.
    # depth stays in bytes and a word index is still scaled by the field's
    # byte stride, exactly as for byte_mem, so _real_mem_state/_real_mem_addr
    # are unchanged.
    #
    # ONE op per field (leaf path).  Reads are discovered lazily as the body
    # lowers, so a read cannot emit the op; it reserves a `pyc.wire` and
    # registers itself as a read port, and `_real_mem_ensure_all` emits the
    # single op (with every read and write port) and back-fills the wires.
    # CHIRRTL cmem/smem reads map exactly: "infer" ports read
    # asynchronously, "read" ports reuse the registered addr_q (so data is
    # the committed array at the registered address, like the reg-bank
    # lowering).  pyc.sync_mem_nm is not used: it is registered old-data read
    # (reg-banks return new data).
    #
    # Write ports are one per mport.  Several connects on ONE mport are not
    # several write ports: FIRRTL resolves them by connect priority (LAST
    # connect wins, see _fold_pairs) while the op resolves same-address
    # conflicts by port index, so they are folded into one port first.
    def _mem_field_op_name(self, info: dict, field: str) -> str:
        """Storage-op name of one leaf field of a real memory, by VECTOR INDEX.

        `_mem_op_name` hands out `..._mem_<n>` in emission order, i.e. the order in
        which reads of the fields happen to be resolved first. For a vector-of-UInt
        memory such as Chisel's byte-lane `smem mem : UInt<8>[8][N]` that order is the
        order of the `cat` that reassembles the read data (MSB lane first), so the
        lane numbering came out reversed w.r.t. the FIRRTL vector index and w.r.t.
        firtool's `wdata_0 = data[7:0]`. The model is self-consistent either way, but
        anything that addresses the lanes from outside (a testbench loading an image
        into the generated byte-lane arrays, a VCD/trace viewer) needs `<n>` to track
        the vector index.

        So the first time any field of a memory is named, a CONTIGUOUS block of
        numbers `[base+1 .. base+N]` (N = number of leaf fields) is reserved from the
        module-wide counter, and field `[k]` is pinned to `base+k+1`. Contiguity and
        the shared counter keep names unique across the module's other memories; a
        field that is never emitted just leaves a hole in the block (harmless: names
        only have to be unique).
        """
        names = info.setdefault("field_op_names", {})
        n = names.get(field)
        if n is not None:
            return n
        if "op_base" not in info:
            info["op_base"] = self._mem_op_seq
            self._mem_op_seq += len(info["leaf_types"])
        k = 0
        for p, _t in info["leaf_types"]:
            if p == field:
                break
            k += 1
        else:
            k = len(info["leaf_types"])
            info["op_base"] += 1
            self._mem_op_seq += 1
        n = f"{self.symbol}_mem_{info['op_base'] + k + 1}"
        while n in self.arg_names_used:  # PYC945: no port-path collision
            n += "_"
        names[field] = n
        return n

    _MAX_MEM_READ_PORTS = 64        # pyc.async_mem_nm: rd_ports in 1..64

    def _or1(self, a: str, b: str) -> str:
        r = self.tmp()
        self.lines.append(f"  {r} = pyc.or {a}, {b} : i1, i1 -> i1")
        return r

    def _and1(self, a: str, b: str) -> str:
        r = self.tmp()
        self.lines.append(f"  {r} = pyc.and {a}, {b} : i1, i1 -> i1")
        return r

    def _real_mem_state(self, info: dict, field: str, lw: int) -> dict:
        st = info.setdefault("fields", {}).setdefault(field, {})
        if "abw" not in st:
            nbytes = max((lw + 7) // 8, 1)
            nb2 = 1 << (nbytes - 1).bit_length()  # pow2 byte stride
            st["w"] = lw
            st["pad"] = nb2 * 8
            st["nb2"] = nb2
            st["abw"] = idx_width(info["depth"]) + (nb2 - 1).bit_length()
            if info["decl"].kind == "smem":
                st["abw"] = idx_width(info["depth"])
        return st

    def _real_mem_baddr(self, eaddr: str, abits: int, st: dict) -> str:
        """Memory address of an entry: the index shifted up to the address width."""
        sh = st["abw"] - abits
        if sh:
            wide, _w, _s = self._extend(eaddr, abits, False, abits + sh, False)
            t = self.tmp()
            self.lines.append(
                f"  {t} = pyc.shli {wide} {{amount = {sh}}} : i{abits + sh}")
            eaddr, abits = t, abits + sh
        raddr, _w2, _s2 = self._extend(eaddr, abits, False, st["abw"], False)
        return raddr

    def _real_mem_write_ops(self, info: dict, field: str) -> tuple:
        """(wvalid, waddr, wdata, wstrb) for one field's single write port."""
        s = info["decl"].name
        st = info["fields"][field]
        pad, nb2, abw = st["pad"], st["nb2"], st["abw"]
        abits = idx_width(info["depth"])
        wports = [(pn, pi) for pn, pi in self.memport_info.items()
                  if pi["decl"].mem == s
                  and any(path == field for _c, path, _v, _r in pi["writes"])]
        if len(wports) > 1:
            raise _RealMemCycle(f"{len(wports)} write ports on one field")
        if not wports:
            return (self._const(0, 1), self._const(0, abw),
                    self._const(0, pad), self._const(0, nb2))
        _pn, pi = wports[0]
        wv = None
        for c, path, _v, _r in pi["writes"]:
            if path != field:
                continue
            cv = self._const(1, 1) if c is None else self._resolve_cond(c)
            wv = cv if wv is None else self._or1(wv, cv)
        if wv is None:
            wv = self._const(0, 1)
        wd = self._memport_data(pi, field, pad)
        addr, _aw, _as = self._resolve_value(pi["decl"].index, abits, False)
        wa = self._real_mem_baddr(addr, abits, st)
        if nb2 == 1:
            ws = wv
        else:
            # Replicate the 1-bit write enable across all byte lanes.
            ones = self._const((1 << nb2) - 1, nb2)
            zeros = self._const(0, nb2)
            ws = self.tmp()
            self.lines.append(
                f"  {ws} = pyc.mux {wv}, {ones}, {zeros} : "
                f"i1, i{nb2}, i{nb2} -> i{nb2}")
        return (wv, wa, wd, ws)

    def _real_mem_op(self, info: dict, field: str, raddr_b: str) -> str:
        st = info["fields"][field]
        if st.get("resolving"):
            raise _RealMemCycle("comb read->write cycle")
        st["resolving"] = True
        try:
            wops = st.get("wops")
            if wops is None:
                wops = self._real_mem_write_ops(info, field)
                st["wops"] = wops
        except _RealMemCycle:
            st["failed"] = True
            raise
        finally:
            st["resolving"] = False
        wv, wa, wd, ws = wops
        ren = self._const(1, 1)
        attrs = (f'depth = {info["depth"] * st["nb2"]}, '
                 f'name = "{self._mem_field_op_name(info, field)}", rd_ports = 1, '
                 'wr_ports = 1, '
                 'operandSegmentSizes = array<i32: 1, 1, 1, 1, 1, 1, 1>')
        init = st.get("init")
        if init:
            attrs += f', init = "{init}"'
        bm = self.tmp()
        self.lines.append(
            f'  {bm} = "pyc.async_mem_nm"({ren}, {raddr_b}, {wv}, {wa}, '
            f'{wd}, {ws}, {self._clock_arg()}) {{{attrs}}} : '
            f'(i1, i{st["abw"]}, i1, i{st["abw"]}, i{st["pad"]}, '
            f'i{st["nb2"]}, !pyc.clock) -> i{st["pad"]}')
        return bm

    def _real_mem_sync_op(self, info: dict, field: str, raddr_b: str,
                          ren: str) -> str:
        st = info["fields"][field]
        if st.get("resolving"):
            raise _RealMemCycle("sync read->write cycle")
        st["resolving"] = True
        try:
            wops = st.get("wops")
            if wops is None:
                wops = self._real_mem_write_ops(info, field)
                st["wops"] = wops
        except _RealMemCycle:
            st["failed"] = True
            raise
        finally:
            st["resolving"] = False
        wv, wa, wd, ws = wops
        attrs = (f'depth = {info["depth"]}, '
                 f'name = "{self._mem_field_op_name(info, field)}", read_mode = "forward", '
                 'rd_ports = 1, wr_ports = 1, '
                 'operandSegmentSizes = array<i32: 1, 1, 1, 1, 1, 1, 1>')
        bm = self.tmp()
        self.lines.append(
            f'  {bm} = "pyc.sync_mem_nm"({ren}, {raddr_b}, {wv}, {wa}, '
            f'{wd}, {ws}, {self._clock_arg()}) {{{attrs}}} : '
            f'(i1, i{st["abw"]}, i1, i{st["abw"]}, i{st["pad"]}, '
            f'i{st["nb2"]}, !pyc.clock) -> i{st["pad"]}')
        return bm

    def _real_mem_raddr(self, info: dict, decl, st: dict) -> str:
        abits = idx_width(info["depth"])
        declinfo = self.memport_info[decl.name]
        if decl.portkind == "read":
            q_addr = declinfo.get("addr_q")
            if q_addr is None:
                en, addr = self._memport_en_addr(decl.name, declinfo)
                nw, q_addr = self.tmp(), self.tmp()
                self.lines.append(f"  {nw} = pyc.wire : i{abits}")
                self.lines.append(
                    f"  {q_addr} = pyc.reg {self._clock_arg()}, {self.rst_arg}, "
                    f"{en}, {nw}, {self._const(0, abits)} : i{abits}")
                self.lines.append(f"  pyc.assign {nw}, {addr} : i{abits}")
                declinfo["addr_q"] = q_addr
            eaddr = q_addr
        else:  # infer: asynchronous read at the declared index
            eaddr, _aw, _as = self._resolve_value(decl.index, abits, False)
        return self._real_mem_baddr(eaddr, abits, st)

    def _real_mem_read(self, info: dict, field: str, lw: int, ls: bool,
                       decl) -> tuple:
        st = self._real_mem_state(info, field, lw)
        if st.get("failed"):
            return self._const(0, lw), lw, ls
        cache = st.setdefault("reads", {})
        if decl.name in cache:
            return cache[decl.name], lw, ls
        if decl.portkind not in ("infer", "read"):
            raise LowerError(f"read of {decl.portkind} mem port {decl.name}")
        if st.get("resolving"):
            raise _RealMemCycle("comb read->write cycle")
        try:
            if info["decl"].kind == "smem":
                declinfo = self.memport_info[decl.name]
                en, addr = self._memport_en_addr(decl.name, declinfo)
                abits = idx_width(info["depth"])
                raddr_b, _w2, _s2 = self._extend(addr, abits, False,
                                                 st["abw"], False)
                bm = self._real_mem_sync_op(info, field, raddr_b, en)
            else:
                raddr_b = self._real_mem_raddr(info, decl, st)
                bm = self._real_mem_op(info, field, raddr_b)
        except _RealMemCycle as exc:
            # hard error: silently stubbing multi-write-port or cyclic
            # memories produces wrong simulation results; the module
            # goes through the emit_error stub path (loud failure)
            raise LowerError(
                f"memory {info['decl'].name}.{field} cannot use byte_mem "
                f"({exc}); pyc.byte_mem supports 1R1W only — multi-port "
                f"deep memories require reg-bank (depth<=cap) or explicit "
                f"--stub-oversized-mems")
        ssa = bm
        if st["pad"] != lw:
            ssa, _tw = self._trunc(ssa, st["pad"], lw)
        cache[decl.name] = ssa
        return ssa, lw, ls

    def _emit_real_mems(self) -> None:
        """Emit the async_mem_nm op of every real memory.  Called from
        `_emit_return` once all output expressions are resolved, so every
        read port has been registered."""
        for _mname, info in self.mems.items():
            if info.get("real"):
                self._real_mem_ensure_all(info)

    def _real_mem_ensure_all(self, info: dict) -> None:
        """Emit byte_mem ops for write-only fields (read fields emit lazily)."""
        s = info["decl"].name
        for field, t in info["leaf_types"]:
            st = self._real_mem_state(info, field, t.width)
            if st.get("failed") or st.get("wops"):
                continue
            has_writes = any(pi["decl"].mem == s
                             and any(path == field
                                     for _c, path, _v, _r in pi["writes"])
                             for pi in self.memport_info.values())
            if not has_writes and not st.get("reads"):
                continue  # dead field: no storage op needed
            try:
                self._real_mem_op(info, field, self._const(0, st["abw"]))
            except _RealMemCycle as exc:
                raise LowerError(
                    f"memory {s}{field} cannot use byte_mem ({exc}); "
                    f"multi-port deep memories are unsupported — use "
                    f"--stub-oversized-mems to explicitly stub")

    # ---- return ----------------
    def _emit_return(self) -> None:
        outs = []
        for p in self.mod.ports:
            for lf in self.port_leaves(p):
                if not lf.is_input:
                    outs.append(lf)
        if not outs:
            # a read is only ever discovered while resolving an expression,
            # and with no outputs nothing below resolves one: emit now
            self._emit_real_mems()
            self.lines.append("  return")
            return
        vals = []
        for lf in outs:
            if lf.key() in self.flush_rst_out_leaves:
                # reset-typed output carried as i1 data: fold it like any
                # data leaf so the converted input reaches the caller.
                ssa, _w, _s = self._fold_pairs(lf.drivers, 1, False)
                vals.append(ssa)
            elif lf.is_clockish:
                vals.append(self._clockish_value(lf))
            else:
                ssa, _w, _s = self._fold_driver(lf.drivers, lf)
                vals.append(ssa)
        # Every read port is known once the output expressions are resolved.
        # The ops go here, before `return`: MLIR requires func.return to be
        # the last op of the block.  Each read reserved a `pyc.wire` in the
        # body, so ops may reference forward and back-fill them afterwards.
        self._emit_real_mems()
        if len(vals) == 1:
            self.lines.append(f"  return {vals[0]} : {self._sig_type(outs[0])}")
        else:
            self.lines.append(
                f"  return {', '.join(vals)} : "
                f"{', '.join(self._sig_type(lf) for lf in outs)}")

    # ---------------- clockish resolution ----------------
    def _resolve_clock_leaf_raw(self, lf: Leaf, seen: set) -> tuple:
        """Trace a clock leaf under FIRRTL last-connect semantics.

        Returns:
          ('leaf', input_port_Leaf)  -- resolved cleanly to a module input clock
          ('const0', None)           -- resolved cleanly to constant-0 / invalidated clock
          ('approx', None)           -- cannot resolve cleanly (gated / muxed / data clock)

        Only the LAST unconditional driver counts: an `invalidate` or a
        default `asClock(0)` written before it is completely overwritten, and
        a conditional driver after it means the clock is muxed.  This is
        what lets a whole-bundle connect (`u.auto.in <= auto.in`, carrying
        `.member.sbus_0.clock` in the residual path) resolve through
        Diplomacy's ClockGroup / FixedClockBroadcast pass-throughs to a
        real input clock instead of the never-toggling pyc_clk tie-off.
        """
        decl = self.env.decls.get(lf.root)
        if lf.is_input and isinstance(decl, Port):
            return ("leaf", lf)
        k = lf.key()
        if k in seen:
            return ("approx", None)
        seen = seen | {k}
        if not lf.drivers:
            return ("const0", None)
        last_uncond = -1
        for i, (cond, _val, _rel) in enumerate(lf.drivers):
            if cond is None:
                last_uncond = i
        if last_uncond < 0 or last_uncond != len(lf.drivers) - 1:
            return ("approx", None)
        _cond, val, rel = lf.drivers[last_uncond]
        if val is None:
            return ("const0", None)
        return self._resolve_clock_expr_raw(val, rel or "", seen)

    # ---------------- reset net classification ----------------
    def _is_i1_key(self, key: str) -> bool:
        return key in self.flush_rst_leaves

    def _leaf_at(self, root: str, path: str):
        """Leaf of a static ref chain (also registers it), or None."""
        lf = self.leaves.get(root + path)
        if lf is not None:
            return lf
        decl = self.env.decls.get(root)
        t0 = self.env.types.get(root)
        if decl is None or t0 is None:
            return None
        try:
            t = self._nav(t0, path, root)
        except LowerError:
            return None
        is_in = isinstance(decl, Inst) or (
            isinstance(decl, Port) and decl.direction == "input")
        return self.leaf(root, path, t, is_input=is_in)

    @staticmethod
    def _peel_ref(e):
        """(root, static path) for a ref/subfield/subindex chain, else None."""
        if e.kind == "ref":
            return e.name, ""
        if e.kind not in ("subfield", "subindex"):
            return None
        parts, cur = [], e
        while cur.kind in ("subfield", "subindex"):
            parts.append(("f", cur.name) if cur.kind == "subfield"
                         else ("i", cur.idx))
            cur = cur.base
        if cur.kind != "ref":
            return None
        parts.reverse()
        path = "".join("." + v if k == "f" else f"[{v}]" for k, v in parts)
        return cur.name, path

    def _reset_leaf_net(self, lf: Leaf, seen=None) -> bool:
        """True when lf carries a plain reset net (last connect wins)."""
        if lf.kind not in ("reset", "asyncreset"):
            return False
        if self._is_i1_reset_leaf(lf):
            return False
        decl = self.env.decls.get(lf.root)
        if isinstance(decl, Inst) and not lf.is_input:
            # An output the callee variant returns as i1 data is not a
            # !pyc.reset net: the consumer must become a variant as well.
            if lf.path in self.variant_i1_outs.get(lf.root, ()):
                return False
            return True       # instance output: a reset source net
        if lf.is_input and isinstance(decl, Port):
            return True
        # last-connect-wins: only an unconditional last driver overrides the
        # earlier connects, so a plain net is decided by that one alone
        ds = lf.drivers
        if not ds:
            return False
        cond, val, rel = ds[-1]
        if cond is not None or val is None:
            return False
        return self._reset_expr_net(val, seen, rel or "")

    def _reset_expr_net(self, e, seen=None, rel: str = "") -> bool:
        """True when a reset/asyncreset-typed expression resolves to a
        !pyc.reset SSA (as opposed to active-high i1 data).  `rel` is the
        residual path of a bulk connect (driver record suffix)."""
        if e is None or e.kind == "lit":
            return False
        seen = set() if seen is None else seen
        k = id(e)
        if k in seen:
            return False
        seen.add(k)
        ref = self._peel_ref(e)
        if ref is not None:
            root, path = ref
            path += rel or ""
            if self._is_i1_key(root + path):
                return False
            decl = self.env.decls.get(root)
            if decl is None or isinstance(decl, (MemPort, MemDecl)):
                return False
            if isinstance(decl, Port):
                try:
                    t = self._nav(decl.type, path, root)
                except LowerError:
                    return False
                if t.kind not in ("reset", "asyncreset"):
                    return False
                lf = self.leaves.get(root + path)
                if lf is None:
                    return decl.direction == "input"
                return lf.is_input
            if isinstance(decl, Node):
                t0 = self.env.types.get(root)
                if t0 is None:
                    return False
                try:
                    t = self._nav(t0, path, root)
                except LowerError:
                    return False
                if t.kind not in ("reset", "asyncreset"):
                    return False
                return self._reset_expr_net(decl.expr, seen)
            if isinstance(decl, (Wire, Inst)):
                lf = self._leaf_at(root, path)
                if lf is None or lf.kind not in ("reset", "asyncreset"):
                    return False
                return self._reset_leaf_net(lf, seen)
            return False
        if e.kind == "prim":
            if rel:
                return False
            if e.op == "asAsyncReset" and e.args:
                return self._reset_expr_net(e.args[0], seen)
            return False
        return False

    def _reset_net_ssa(self, e, seen=None, rel: str = ""):
        """!pyc.reset SSA for a plain reset-net expression, else None."""
        if e is None or e.kind == "lit":
            return None
        seen = set() if seen is None else seen
        k = id(e)
        if k in seen:
            return None
        seen.add(k)
        ref = self._peel_ref(e)
        if ref is not None:
            root, path = ref
            path += rel or ""
            if self._is_i1_key(root + path):
                return None
            decl = self.env.decls.get(root)
            if isinstance(decl, Port):
                try:
                    t = self._nav(decl.type, path, root)
                except LowerError:
                    return None
                if t.kind not in ("reset", "asyncreset"):
                    return None
                lf = self._leaf_at(root, path)
                if lf is None or not lf.is_input or self._is_i1_reset_leaf(lf):
                    return None
                return self._arg_ssa(lf)
            if isinstance(decl, Inst):
                # An instance OUTPUT leaf (e.g. a FixedClockBroadcast's
                # anon_out.reset) is driven by the instance itself: it has no
                # connect drivers, so following `lf.drivers` returns None and
                # the caller falls back to the pyc_rst tie-off -- which silently
                # detaches the whole reset domain from its real reset. Resolve it
                # through the instance's own SSA result instead (same lookup
                # _reset_leaf_ssa does for a directly-named output leaf).
                lf = self._leaf_at(root, path)
                if lf is None or lf.kind not in ("reset", "asyncreset"):
                    return None
                if not lf.is_input:
                    return self.inst_out_ssa.get((root, path))
                ds = lf.drivers
                if not ds:
                    return None
                cond, val, rel2 = ds[-1]
                if cond is not None or val is None:
                    return None
                return self._reset_net_ssa(val, seen, rel2 or "")
            if isinstance(decl, Wire):
                lf = self._leaf_at(root, path)
                if lf is None or lf.kind not in ("reset", "asyncreset"):
                    return None
                ds = lf.drivers
                if not ds:
                    return None
                cond, val, rel2 = ds[-1]
                if cond is not None or val is None:
                    return None
                return self._reset_net_ssa(val, seen, rel2 or "")
            if isinstance(decl, Node):
                t0 = self.env.types.get(root)
                if t0 is None:
                    return None
                try:
                    t = self._nav(t0, path, root)
                except LowerError:
                    return None
                if t.kind not in ("reset", "asyncreset"):
                    return None
                return self._reset_net_ssa(decl.expr, seen)
            return None
        if e.kind == "prim":
            if rel:
                return None
            if e.op == "asAsyncReset" and e.args:
                return self._reset_net_ssa(e.args[0], seen)
        return None

    def _reset_leaf_ssa(self, lf: Leaf):
        """!pyc.reset SSA carried by a reset leaf, or None when it is not a
        plain net (i1 data, dynamic expression, unresolved provider)."""
        if lf.kind not in ("reset", "asyncreset"):
            return None
        decl = self.env.decls.get(lf.root)
        if lf.is_input and isinstance(decl, Port):
            return None if self._is_i1_reset_leaf(lf) else self._arg_ssa(lf)
        if isinstance(decl, Inst) and not lf.is_input:
            return self.inst_out_ssa.get((lf.root, lf.path))
        ds = lf.drivers
        if not ds:
            return None
        cond, val, rel = ds[-1]
        if cond is not None or val is None:
            return None
        return self._reset_net_ssa(val, rel=rel or "")

    def _flush_signal(self, key: str) -> str:
        """Resolved i1 flush for a folded register (after instance emission,
        so reset expressions may read instance outputs)."""
        sig = self.flush_reg_sig.get(key)
        if sig is None:
            sig = self._resolve_reset_data(self.flush_reg_reset[key])
            self.flush_reg_sig[key] = sig
        return sig

    def _resolve_reset_data(self, e) -> str:
        """Active-high i1 view of a reset/asyncreset-typed expression."""
        if e is None:
            return self._const(0, 1)
        if self._reset_expr_net(e):
            ssa, _w, _sg = self._resolve_value(e, None, None)
            z = self.tmp()
            self.lines.append(f"  {z} = pyc.reset_active {ssa} : i1")
            return z
        ssa, w, sg = self._resolve_value(e, 1, False)
        ssa, _w, _ = self._extend(ssa, w, sg, 1, False)
        return ssa

    # ---------------- value resolution (lazy) ----------------
    def tmp(self) -> str:
        self.tmp_n += 1
        return f"%v{self.tmp_n}"

    def _const(self, val: int, width: int) -> str:
        width = max(width, 1)
        val &= (1 << width) - 1
        key = (val, width)
        ssa = self.const_memo.get(key)
        if ssa is not None:
            return ssa
        if val >> 64:  # active bits > 64: pyc.constant would crash the parser
            lo = val & ((1 << 64) - 1)
            hi_width = width - 64
            hi = val >> 64
            lo_ssa = self._const(lo, 64)
            hi_ssa = self._const(hi, hi_width) if hi_width > 64 else \
                self._const_raw(hi, hi_width)
            ssa = self.tmp()
            self.const_lines.append(
                f"  {ssa} = pyc.concat({hi_ssa}, {lo_ssa}) : "
                f"(i{hi_width}, i64) -> i{width}")
            self.const_memo[key] = ssa
            self.const_val[ssa] = key
            return ssa
        ssa = self._const_raw(val, width)
        self.const_memo[key] = ssa
        self.const_val[ssa] = key
        return ssa

    def _const_raw(self, val: int, width: int) -> str:
        ssa = self.tmp()
        self.const_lines.append(f"  {ssa} = pyc.constant {val} : i{width}")
        return ssa

    def _fold_driver(self, drivers, lf: Leaf, path: str = "", base=None) -> tuple:
        if lf.is_clockish:
            return self._clockish_value(lf), 1, False
        return self._fold_pairs(drivers, lf.width, lf.signed(), default=base)
    def _fold_pairs(self, pairs, width: int, signed: bool,
                    default: str | None = None, gate: str | None = None) -> tuple:
        acc = default
        # FIRRTL connect semantics: LAST connect wins.  Pairs are registered
        # in file order, so folding in ORIGINAL order lets later drivers
        # overwrite earlier ones (default+when pattern works correctly).
        #
        # `invalidate` (`val is None`) produces FIRRTL's `InvalidValue`
        # (don't-care), matching CIRCT firtool's ExpandWhens + Canonicalize:
        #   mux(c, x, INVALID) -> x
        #   mux(c, INVALID, x) -> x
        #   INVALID (with no surviving real connect) -> 0 (x-0 convention)
        #
        # `default` = defined fallback SSA value (e.g. memory bank old value);
        # `gate` = extra i1 enable ANDed into every driver's condition.
        for cond, val, rel in pairs:
            if val is None:
                if cond is None and gate is None and default is None:
                    acc = None
                continue
            vssa, vw, vs = self._resolve_value(val, width, signed, rel)
            vt = expr_type(val, self.env)
            if (vt is not None and vt.kind in ("reset", "asyncreset")
                    and self._reset_expr_net(val, rel=rel or "")):
                # reset read as data in a fold: expose the boolean view
                z = self.tmp()
                self.lines.append(f"  {z} = pyc.reset_active {vssa} : i1")
                vssa, vw = z, 1
            vssa, vw, vs = self._extend(vssa, vw, vs, width, vs)
            cssa = None if cond is None else self._resolve_cond(cond)
            if gate is not None:
                cssa = gate if cssa is None else self._and1(cssa, gate)
            if acc is None:
                acc = vssa
            else:
                acc = vssa if cssa is None else self._emit_mux(cssa, vssa, acc, width)
        if acc is None:
            acc = self._const(0, width)
        return acc, width, signed
    def _resolve_cond(self, e: Expr) -> str:
        ssa, w, _s = self._resolve_value(e, None, None)
        if w != 1:
            # over-inferred bare scalar used as a condition: take the LSB
            # (the true FIRRTL width was 1)
            ssa, w2 = self._trunc(ssa, max(w, 1), 1)
            ssa = ssa
        return ssa

    def _resolve_value(self, e: Expr, w, signed, path: str = ""):
        key = (id(e), w, signed, path)
        memo = self.val_memo.get(key)
        if memo is not None:
            return memo
        out = self._resolve_inner(e, w, signed, path)
        self.val_memo[key] = out
        # keep the expr alive: a freed temporary's address can be reused by a
        # later temporary, which would make this id()-keyed entry a false hit
        self._val_keep[id(e)] = e
        return out

    def _resolve_inner(self, e: Expr, w, signed, path: str = "") -> tuple:
        k = e.kind
        if k == "lit":
            if path:
                raise LowerError(f"cannot take path {path} of a literal")
            width = e.width if e.width else max(1, e.value.bit_length())
            ssa = self._const(e.value, width)
            return self._extend(ssa, width, e.signed, w, signed)
        if k == "ref":
            return self._resolve_ref(e.name, path)
        if k in ("subfield", "subindex"):
            if not self._chain_has_dyn(e):
                root, p = self._peel_static(e)
                return self._resolve_ref(root, p + path if not path else
                                         self._join_path(p, path))
        if k == "subaccess" or self._chain_has_dyn(e):
            # chain shape: [ref + static chain][subaccess][static suffix]
            # e.g. entries[idx].tag -> root=entries, idx dynamic, rest=".tag";
            # caller's relative path (leaf suffix within the value) appends
            # after rest so per-element reads stay leaf-accurate.
            rest = ""
            cur = e
            while cur.kind in ("subfield", "subindex"):
                rest = ("." + cur.name if cur.kind == "subfield"
                        else f"[{cur.idx}]") + rest
                cur = cur.base
            if cur.kind != "subaccess":
                raise LowerError(f"access chain rooted in {cur.kind} (aggregate "
                                 f"SSA subfield unsupported in v1)")
            idx_expr = cur.index
            root, sroot_path = self._peel_static(cur.base)
            return self._resolve_subaccess_read(root, sroot_path, idx_expr, w,
                                                signed, rest + path)
        if k == "prim":
            return self._resolve_prim(e, w, signed, path)
        raise LowerError(f"resolve: unsupported expr kind {k}")

    @staticmethod
    def _chain_has_dyn(e: Expr) -> bool:
        cur = e
        while cur is not None and cur.kind in ("subfield", "subindex",
                                               "subaccess"):
            if cur.kind == "subaccess":
                return True
            cur = cur.base
        return False
        if k == "prim":
            return self._resolve_prim(e, w, signed, path)
        raise LowerError(f"resolve: unsupported expr kind {k}")

    @staticmethod
    def _join_path(prefix: str, suffix: str) -> str:
        """Append a leaf suffix (like \"[0]\" or \".f[2]\") to a peeled path."""
        if not suffix:
            return prefix
        if not prefix:
            return suffix
        # suffix may start with '.' or '['; prefix ends with a full segment
        return prefix + suffix

    def _peel_static(self, e: Expr) -> tuple:
        parts = []
        cur = e
        while cur.kind in ("subfield", "subindex"):
            parts.append(("f", cur.name) if cur.kind == "subfield"
                         else ("i", cur.idx))
            cur = cur.base
        if cur.kind != "ref":
            raise LowerError(f"access chain rooted in {cur.kind} (aggregate "
                             f"SSA subfield unsupported in v1)")
        parts.reverse()
        path = "".join("." + v if k == "f" else f"[{v}]" for k, v in parts)
        return cur.name, path

    def _resolve_subaccess_read(self, root, path, idx, w, signed,
                                suffix: str = "") -> tuple:
        decl = self.env.decls.get(root)
        if isinstance(decl, MemPort):
            # dynamic index select over per-element reads is not expressible
            # through a single port; v1 rejects (counted)
            self.stats["dyn_read_err"] += 1
            raise LowerError(
                f"dynamic subaccess read on mem port {root}{path} unsupported")
        # static structure leaf-by-leaf select tree
        base_t = self._decl_type(decl, root) if decl is not None else None
        if base_t is None:
            raise LowerError(f"subaccess on {root} ({type(decl).__name__})")
        pre_t = self._nav(base_t, path, root)
        if pre_t.kind != "vector":
            raise LowerError(f"subaccess on non-vector {root}{path}")
        t_at = self._nav(pre_t.elem, suffix, f"{root}{path}[i]") if suffix \
            else pre_t.elem
        vals = []
        lw = ls = None
        ib = idx_width(pre_t.size)
        for ei in range(pre_t.size):
            ssa, lw, ls = self._resolve_ref(
                root, f"{path}[{ei}]" + suffix)
            vals.append(ssa)
        if lw is None:
            lw, ls = w, signed
        n = 1
        while n < len(vals):
            n <<= 1
        zero = self._const(0, lw)
        vals.extend([zero] * (n - len(vals)))

        def build(lo: int, hi: int) -> str:
            if hi - lo == 1:
                return vals[lo]
            mid = (lo + hi) // 2
            cond = self._resolve_cond(Expr(kind="prim", op="lt", args=[
                idx, Expr(kind="lit", value=mid, width=ib)]))
            return self._emit_mux(cond, build(lo, mid), build(mid, hi), lw)

        return build(0, n), lw, ls

    def _resolve_ref(self, root: str, path: str) -> tuple:
        decl = self.env.decls.get(root)
        if decl is None:
            raise LowerError(f"reference to undeclared {root!r}")
        if isinstance(decl, Port):
            t = self._nav(decl.type, path, root)
            if t.kind in ("bundle", "vector"):
                return self._agg_value(root, path, t, is_input=None)
            lf = self.leaf(root, path, t)
            if lf.is_zw:
                return self._const(0, 1), 1, False
            if lf.is_input:
                return self._leaf_value(lf)
            return self._fold_driver(lf.drivers, lf)
        if isinstance(decl, (Wire, Reg)):
            try:
                t = self._nav(decl.type, path, root)
            except LowerError:
                if path and decl.type.kind == "bundle":
                    # aggregate field mismatch (issue #49): accessed field
                    # doesn't exist on this wire/reg's type — don't-care
                    return self._const(0, 1), 1, False
                raise
            if t.kind in ("bundle", "vector"):
                return self._agg_value(root, path, t)
            lf = self.leaf(root, path, t)
            if (isinstance(decl, Wire) and lf.drivers
                    and lf.kind in ("reset", "asyncreset")
                    and not self._reset_leaf_net(lf)):
                return self._fold_pairs(lf.drivers, 1, False)
            if lf.is_clockish:
                return self._clockish_value(lf), 1, False
            if lf.is_zw:
                return self._const(0, 1), 1, False
            store = self.wire_ssa if isinstance(decl, Wire) else self.reg_ssa
            ssa = store.get(lf.key())
            if ssa is None:
                raise LowerError(f"leaf {lf.full()} missing SSA")
            return ssa, lf.width, lf.signed()
        if isinstance(decl, Node):
            return self._resolve_node(decl, path)
        if isinstance(decl, Inst):
            t = self._nav(decl_t(decl, self.env), path, root)
            if t.kind in ("bundle", "vector"):
                return self._agg_value_inst(root, path, t)
            lf = self.leaf(root, path, t, is_input=True)
            out = self._inst_leaf_ssa(lf.root, lf.path)
            if out is not None:
                if lf.is_clockish:
                    return out, 1, False
                return out, lf.width, lf.signed()
            if (lf.kind in ("reset", "asyncreset") and lf.drivers
                    and not self._reset_leaf_net(lf)):
                return self._fold_pairs(lf.drivers, 1, False)
            if lf.is_clockish:
                return self._clockish_value(lf), 1, False
            self._note_ext_forward_ref(decl, lf)
            ssa, _w, _s = self._fold_driver(lf.drivers, lf)
            return ssa, lf.width, lf.signed()
        if isinstance(decl, MemPort):
            return self._resolve_memport_read(decl, path)
        if isinstance(decl, MemDecl):
            raise LowerError(f"direct read of memory {root} (use mport)")
        raise LowerError(f"reference {root} of unsupported kind")

    def _note_ext_forward_ref(self, inst, lf: Leaf) -> None:
        """Report an ext-module output read before its instance was emitted
        (it folds to 0 because ext outputs are not pre-wired)."""
        mod = self.circuit.modules.get(inst.module)
        if mod is None or not mod.ext:
            return
        key = (inst.name, lf.root, lf.path)
        if key in self._ext_fwd_noted:
            return
        self._ext_fwd_noted.add(key)
        self.note("ext_out_forward_ref",
                  f"{self.mod.name}.{lf.root}{lf.path}: ext output read "
                  "before emission, folded to 0")

    def _agg_value_inst(self, root: str, path: str, t: FirType) -> tuple:
        """Whole-aggregate value of an instance result bundle."""
        def build(p, tt):
            if tt.kind in ("uint", "sint") and tt.width == 0:
                return None
            if tt.kind == "bundle":
                parts = [x for x in (build(p + "." + n, ft)
                                     for n, _fl, ft in tt.fields) if x]
            elif tt.kind == "vector":
                parts = [x for x in (build(p + f"[{i}]", tt.elem)
                                     for i in range(tt.size)) if x]
                parts.reverse()
            else:
                ssa = self._inst_leaf_ssa(root, p)
                if ssa is None:
                    raise LowerError(f"instance output leaf {root}{p} missing")
                return ssa, tt.width, False
            total = sum(x[1] for x in parts)
            ssa = self.tmp()
            args = ", ".join(x[0] for x in parts)
            tys = ", ".join(f"i{x[1]}" for x in parts)
            self.lines.append(
                f"  {ssa} = pyc.concat({args}) : ({tys}) -> i{total}")
            return ssa, total, False
        return build(path, t)

    def _agg_value(self, root: str, path: str, t: FirType,
                   is_input: bool = False) -> tuple:
        """Whole-aggregate value = concat of leaf values (firtool layout:
        bundle fields msb-first in declaration order; vector [0] = lsb)."""
        def build(p: str, tt: FirType) -> tuple:
            if tt.kind in ("uint", "sint") and tt.width == 0:
                return (self._const(0, 1), 1, False)
            if tt.kind in ("bundle", "vector"):
                parts = []
                if tt.kind == "bundle":
                    for i, (n, _fl, ft) in enumerate(tt.fields):
                        x = build(p + "." + n, ft)
                        if x is not None:
                            parts.append(x)
                else:
                    for i in range(tt.size):
                        x = build(p + f"[{i}]", tt.elem)
                        if x is not None:
                            parts.append(x)
                    parts.reverse()  # vector lsb-first -> msb-first concat args
                total = sum(x[1] for x in parts)
                ssa = self.tmp()
                args = ", ".join(x[0] for x in parts)
                tys = ", ".join(f"i{x[1]}" for x in parts)
                self.lines.append(
                    f"  {ssa} = pyc.concat({args}) : ({tys}) -> i{total}")
                return ssa, total, False
            lf = self.leaf(root, p, tt, is_input=(is_input is True))
            if lf.is_input:
                return (self._arg_ssa(lf), lf.width, lf.signed())
            ssa, w, s = self._fold_driver(lf.drivers, lf)
            return ssa, w, s
        return build(path, t)

    def _leaf_value(self, lf: Leaf) -> tuple:
        if lf.is_clockish:
            # raw !pyc.clock/!pyc.reset; data-context consumers convert
            return self._arg_ssa(lf), 1, False
        return self._arg_ssa(lf), lf.width, lf.signed()

    def _resolve_node(self, node: Node, path: str) -> tuple:
        key = (node.name, path)
        if key in self.node_memo:
            ssa, nw, ns = self.node_memo[key]
            return ssa, nw, ns
        if key in self.node_busy:
            raise LowerError(f"combinational cycle through node {node.name}{path}")
        self.node_busy.add(key)
        try:
            t = expr_type(node.expr, self.env)
            try:
                lt = self._nav(t, path, node.name) if path else t
            except LowerError:
                if path and t.kind == "bundle":
                    # aggregate field mismatch (issue #49): the accessed
                    # field doesn't exist on this node's value type — treat
                    # as don't-care (constant 0), consistent with FIRRTL
                    # invalidate semantics
                    return self._const(0, 1), 1, False
                raise
            if path and node.expr.kind == "prim":
                # structural prim (e.g. mux of bundles): pass the sub-path
                # through to the prim resolver instead of rebasing the expr
                ssa, nw, ns = self._resolve_value(
                    node.expr, lt.width, lt.kind == "sint", path)
            else:
                val = node.expr
                if path:
                    val = self._rebase(val, path)
                ssa, nw, ns = self._resolve_value(val, lt.width,
                                                  lt.kind == "sint")
            self.node_memo[key] = (ssa, nw, ns)
        finally:
            self.node_busy.discard(key)
        return ssa, nw, ns

    def _rebase(self, e: Expr, path: str) -> Expr:
        segs = _path_segments(path)
        for seg in segs:  # leftmost segment wraps first (outermost)
            if seg.startswith("."):
                e = Expr(kind="subfield", base=e, name=seg[1:])
            else:
                e = Expr(kind="subindex", base=e, idx=int(seg[1:-1]))
        return e

    def _resolve_memport_read(self, decl: MemPort, path: str) -> tuple:
        info = self.mems[decl.mem]
        if info.get("stub"):
            return self._const(0, 1), 1, False
        field = path
        if field and not field.startswith((".", "[")):
            field = "." + field
        names = [p for p, _t in info["leaf_types"]]
        if field == "" and len(names) == 1:
            field = names[0]
        elif field not in names:
            raise LowerError(
                f"mem port read {decl.name}{path}: field {field!r} not in mem "
                f"{decl.mem} ({names})")
        lt = dict(info["leaf_types"])[field]
        lw, ls = lt.width, lt.kind == "sint"
        if info.get("real"):
            return self._real_mem_read(info, field, lw, ls, decl)
        depth = info["depth"]
        abits = idx_width(depth)
        banks = info["banks"][field]
        declinfo = self.memport_info[decl.name]
        if decl.portkind == "infer":
            addr, _aw, _as = self._resolve_value(decl.index, abits, False)
            acc = None
            for i, (_nw, q) in enumerate(banks):
                hit = self._addr_en_hit(addr, self._const(1, 1), i, depth)
                acc = q if acc is None else self._emit_mux(hit, q, acc, lw)
            return acc, lw, ls
        if decl.portkind == "read":
            q_addr = declinfo.get("addr_q")
            if q_addr is None:
                en, addr = self._memport_en_addr(decl.name, declinfo)
                nw, q_addr = self.tmp(), self.tmp()
                self.lines.append(f"  {nw} = pyc.wire : i{abits}")
                self.lines.append(
                    f"  {q_addr} = pyc.reg {self._clock_arg()}, {self.rst_arg}, "
                    f"{en}, {nw}, {self._const(0, abits)} : i{abits}")
                self.lines.append(f"  pyc.assign {nw}, {addr} : i{abits}")
                declinfo["addr_q"] = q_addr
            acc = None
            for i, (_nw, q) in enumerate(banks):
                hit = self._addr_en_hit(q_addr, self._const(1, 1), i, depth)
                acc = q if acc is None else self._emit_mux(hit, q, acc, lw)
            return acc, lw, ls
        raise LowerError(f"read of {decl.portkind} mem port {decl.name}")

    # ---------------- primitives ----------------
    def _resolve_prim(self, e: Expr, w, signed, path: str = "") -> tuple:
        op = e.op
        if op == "mux":
            sel = self._resolve_cond(e.args[0])
            ta, tb = expr_type(e.args[1], self.env), expr_type(e.args[2], self.env)
            ot = _widen_type(ta, tb)
            otw = max(_agg_total_width(ot), 1)
            a, aww, aas = self._resolve_value(e.args[1], otw,
                                              ot.kind == "sint", path)
            b, bww, bbs = self._resolve_value(e.args[2], otw,
                                              ot.kind == "sint", path)
            a, _aw2, _ = self._extend(a, aww, aas, otw, aas)
            b, _bw2, _ = self._extend(b, bww, bbs, otw, bbs)
            ssa = self._emit_mux(sel, a, b, otw)
            # a SInt mux result must sign-extend on further widening
            # (FIRRTL MuxPad); extending unsigned truncates high 1s
            return self._extend(ssa, otw, ot.kind == "sint", w, signed)
        if path:
            raise LowerError(f"cannot take path {path} of primop {op} result "
                             f"(aggregate primops unsupported in v1)")
        if op == "cat":
            parts = []
            for arg in e.args:
                t = expr_type(arg, self.env)
                if t.kind in ("uint", "sint") and t.width == 0:
                    continue  # zero-width operand contributes nothing
                ssa, aw, _ = self._resolve_value(arg, None, None)
                parts.append((ssa, aw))
            if not parts:
                return self._const(0, max(w, 1)), max(w, 1), False
            if len(parts) == 1:
                ssa, tw = parts[0]
            else:
                total = sum(x[1] for x in parts)
                ssa = self.tmp()
                args = ", ".join(x[0] for x in parts)
                tys = ", ".join(f"i{x[1]}" for x in parts)
                self.lines.append(
                    f"  {ssa} = pyc.concat({args}) : ({tys}) -> i{total}")
                tw = total
            tw = max(tw, 1)
            return self._extend(ssa, tw, False, w, signed)
        if op == "bits":
            x, xw, xs = self._resolve_value(e.args[0], None, None)
            hi, lo = e.consts[0], e.consts[1]
            if lo > hi:
                raise LowerError(
                    f"bits(i{xw})[{hi}:{lo}] out of range: arg={e.args[0]} "
                    f"module={self.mod.name}")
            if hi >= xw:
                # bare-UInt width inference may produce too-narrow a result
                # (issue #47); zero-extend the operand so the extraction can
                # proceed — preserves non-tag logic instead of stubbing the
                # whole module
                x, xw, xs = self._extend(x, xw, xs, hi + 1, False)
            n = hi - lo + 1
            if lo == 0 and n == xw:
                ssa = x
            else:
                ssa = self.tmp()
                attr = f"{{lsb = {lo}}}" if n == 1 else f"{{lsb = {lo}, msb = {hi}}}"
                self.lines.append(
                    f"  {ssa} = pyc.extract {x} {attr} : i{xw} -> i{n}")
            return self._extend(ssa, n, False, w, signed)
        if op in ("head", "tail", "pad", "shl", "shr"):
            return self._resolve_widthop(e, w, signed)
        if op == "cvt":
            x, xw, xs = self._resolve_value(e.args[0], None, None)
            ssa = self.tmp()
            self.lines.append(
                f"  {ssa} = pyc.{'sext' if xs else 'zext'} {x} : i{xw} -> i{xw + 1}")
            return self._extend(ssa, xw + 1, True, w, signed)
        if op == "neg":
            t = expr_type(e.args[0], self.env)
            x, xw, xs0 = self._resolve_value(e.args[0], None, None)
            x, xw, _ = self._extend(x, xw, xs0, t.width + 1, False)
            z = self._const(0, t.width + 1)
            ssa = self.tmp()
            self.lines.append(
                f"  {ssa} = pyc.sub {z}, {x} : i{t.width + 1}, i{t.width + 1} -> i{t.width + 1}")
            return self._extend(ssa, t.width + 1, t.kind == "sint", w, signed)
        if op in ("andr", "orr", "xorr"):
            return self._resolve_reduce(e, w, signed)
        if op in ("asUInt", "asSInt"):
            t = expr_type(e.args[0], self.env)
            if t.kind == "reset" or t.kind == "asyncreset":
                if op == "asSInt":
                    raise LowerError("asSInt on reset unsupported in v1")
                if not self._reset_expr_net(e.args[0]):
                    # i1-reset variant: the port already is active-high data
                    x, xw, xs = self._resolve_value(e.args[0], None, None)
                    return self._extend(x, xw, xs, w, signed)
                x, _xw, _xs = self._resolve_value(e.args[0], None, None)
                ssa = self.tmp()
                self.lines.append(f"  {ssa} = pyc.reset_active {x} : i1")
                return self._extend(ssa, 1, False, w, signed)
            if t.kind == "clock":
                raise LowerError("asUInt on clock unsupported in v1")
            x, xw, _xs = self._resolve_value(e.args[0], None, None)
            # asSInt reinterprets the bit pattern as signed: any later width
            # growth must SIGN-extend (from_s=True); asUInt zero-extends
            return self._extend(x, xw, op == "asSInt", w, signed)
        if op == "asAsyncReset":
            t = expr_type(e.args[0], self.env)
            if t.kind in ("reset", "asyncreset"):
                # reinterpretation: a reset net stays a net, i1 data stays data
                x, _xw, _xs = self._resolve_value(e.args[0], None, None)
                return x, 1, False
            x, xw, xs = self._resolve_value(e.args[0], None, None)
            x, _xw, _ = self._extend(x, xw, xs, 1, False)
            return self._extend(x, 1, False, w, signed)
        if op == "asClock":
            primary = self.clock_leaf
            if primary is None:
                primary = self.pyc_clk_leaf()
            self.stats["approx_clock"] += 1
            self.note("approx_clock",
                      f"{self.mod.name}: asClock(data) -> primary {primary.root}")
            return self._arg_ssa(primary), 1, False
        if op in ("add", "sub", "mul", "and", "or", "xor", "not"):
            return self._resolve_arith(e, w, signed)
        if op in ("eq", "neq", "lt", "leq", "gt", "geq"):
            return self._resolve_cmp(e, w, signed)
        if op in ("dshl", "dshr"):
            return self._resolve_dynshift(e, w, signed)
        if op in ("div", "rem"):
            return self._resolve_div(e, w, signed)
        if op == "validif":
            return self._resolve_value(e.args[1], w, signed, path)
        raise LowerError(f"primop {op} unsupported")

    def _resolve_widthop(self, e: Expr, w, signed) -> tuple:
        op = e.op
        t = expr_type(e.args[0], self.env)
        xs = t.kind == "sint"
        # Resolve the operand at its own natural width (w=None) instead of the
        # declared/inferred type width: for operands typed by a bare `UInt`
        # the type width falls back to 32, which forced a trunc of the real
        # value (e.g. tail(add_i41,1) became trunc i41->i33 + i33[31:0] +
        # sext i32->i40, destroying pc bits 39:32). The final _extend below
        # still applies the requested result width.
        x, xw, _ = self._resolve_value(e.args[0], None, xs)
        n = e.consts[0]
        if op == "pad":
            out = max(xw, n)
            xe, _ew, _ = self._extend(x, xw, xs, out, xs)
            return self._extend(xe, out, xs, w, signed)
        if op == "head":
            if n > xw:
                raise LowerError(f"head(i{xw},{n})")
            if n == 0:
                return self._const(0, 1), 1, False
            ssa = self.tmp()
            self.lines.append(
                f"  {ssa} = pyc.extract {x} {{lsb = {xw - n}, msb = {xw - 1}}} : i{xw} -> i{n}")
            return self._extend(ssa, n, xs, w, signed)
        if op == "tail":
            keep = xw - n
            if keep <= 0:
                if xs:
                    s0 = self.tmp()
                    self.lines.append(
                        f"  {s0} = pyc.extract {x} {{lsb = {xw - 1}}} : i{xw} -> i1")
                    ssa, _ew, _ = self._extend(s0, 1, True, 1, True)
                else:
                    ssa = self._const(0, 1)
                return ssa, 1, xs
            ssa = self.tmp()
            self.lines.append(
                f"  {ssa} = pyc.extract {x} {{lsb = 0, msb = {keep - 1}}} : i{xw} -> i{keep}")
            return self._extend(ssa, keep, xs, w, signed)
        if op == "shl":
            out = xw + n
            xe, _ew, _ = self._extend(x, xw, xs, out, xs)
            ssa = self.tmp()
            self.lines.append(f"  {ssa} = pyc.shli {xe} {{amount = {n}}} : i{out}")
            return self._extend(ssa, out, xs, w, signed)
        if op == "shr":
            out = xw - n
            if out <= 0:
                # FIRRTL shr width = max(xw - n, 0); a 0-bit result is 0
                # (e.g. shr(UInt<2>(3), 2) -> UInt<0>), not the last bit.
                return self._const(0, 1), 1, False
            sh = self.tmp()
            self.lines.append(
                f"  {sh} = pyc.{'ashri' if xs else 'lshri'} {x} {{amount = {n}}} : i{xw}")
            ssa, _ = self._trunc(sh, xw, out)
            return self._extend(ssa, out, xs, w, signed)
        raise LowerError(f"widthop {op}")

    def _resolve_reduce(self, e: Expr, w, signed) -> tuple:
        op = e.op
        t = expr_type(e.args[0], self.env)
        x, xw, xs0 = self._resolve_value(e.args[0], None, None)
        x, xw, _ = self._extend(x, xw, xs0, t.width, t.kind == "sint")
        if op == "andr":
            ones = self._const((1 << xw) - 1, xw)
            ssa = self.tmp()
            self.lines.append(f"  {ssa} = pyc.eq {x}, {ones} : i{xw}, i{xw} -> i1")
        elif op == "orr":
            z = self._const(0, xw)
            q = self.tmp()
            self.lines.append(f"  {q} = pyc.eq {x}, {z} : i{xw}, i{xw} -> i1")
            ssa = self.tmp()
            self.lines.append(f"  {ssa} = pyc.not {q} : i1")
        else:
            cur, curw = x, xw
            while curw > 1:
                half = curw // 2
                hiw = curw - half
                lo = self.tmp()
                self.lines.append(
                    f"  {lo} = pyc.extract {cur} {{lsb = 0, msb = {half - 1}}} : i{curw} -> i{half}")
                hi = self.tmp()
                self.lines.append(
                    f"  {hi} = pyc.extract {cur} {{lsb = {half}, msb = {curw - 1}}} : i{curw} -> i{hiw}")
                # pad shorter half to match longer before xor
                w_max = max(half, hiw)
                if hiw != half:
                    shorter = lo if half < hiw else hi
                    zex = self.tmp()
                    self.lines.append(
                        f"  {zex} = pyc.zext {shorter} : i{min(half, hiw)} -> i{w_max}")
                    lo_s = zex if half < hiw else lo
                    hi_s = hi if half < hiw else zex
                else:
                    lo_s, hi_s = lo, hi
                nxt = self.tmp()
                self.lines.append(
                    f"  {nxt} = pyc.xor {lo_s}, {hi_s} : i{w_max}, i{w_max} -> i{w_max}")
                cur, curw = nxt, w_max
            ssa = cur
        return self._extend(ssa, 1, False, w, signed)

    def _resolve_arith(self, e: Expr, w, signed) -> tuple:
        op = e.op
        if op == "not":
            t = expr_type(e.args[0], self.env)
            x, xw, xs = self._resolve_value(e.args[0], t.width, t.kind == "sint")
            ssa = self.tmp()
            self.lines.append(f"  {ssa} = pyc.not {x} : i{xw}")
            return self._extend(ssa, xw, xs, w, signed)
        if e.args[0] is None or e.args[1] is None:
            # FIRRTL invalidate semantics: a None (don't-care) argument in a
            # boolean/arith expression can safely resolve to constant 0.
            # This occurs when a `when` condition references a signal that
            # was `invalidate`d earlier in the module (issue #48).
            if e.op in ("and", "or", "eq", "neq", "lt", "leq", "gt", "geq"):
                return self._const(0, 1), 1, False
            raise LowerError(f"prim {e.op} None arg: " + str(e)[:80])
        ta, tb = expr_type(e.args[0], self.env), expr_type(e.args[1], self.env)
        if op == "not":
            x, xw, xs = self._resolve_value(e.args[0], ta.width, ta.kind == "sint")
            ssa = self.tmp()
            self.lines.append(f"  {ssa} = pyc.not {x} : i{xw}")
            return self._extend(ssa, xw, xs, w, signed)
        s = (ta.kind == "sint") or (tb.kind == "sint")
        if op in ("add", "sub"):
            out = max(max(ta.width, 0), max(tb.width, 0)) + 1
        elif op == "mul":
            out = max(max(ta.width, 0), 1) + max(max(tb.width, 0), 1)
        else:
            out = max(max(ta.width, 0), max(tb.width, 0), 1)
        a, aw, asg = self._resolve_value(e.args[0], None, None)
        b, bw, bsg = self._resolve_value(e.args[1], None, None)
        # expr_type() reports the 32-bit default for operands declared as bare
        # `UInt`/`SInt` (no width in the FIRRTL reg/wire decl), while the
        # materialised SSA is wider -- e.g. `reg mem_reg_pc : UInt` is really 40
        # bits in Rocket. The type-based width above then yields `out` = 33 for
        # a 40-bit + 32-bit add, so _extend truncates the pc operand
        # (trunc<33,40>) and sign-extends the result back (sext<40,32>), which
        # turns every pc >= 0x8000_0000 into 0xFF80_xxxx. Never let `out` be
        # narrower than the operands actually resolved to.
        if op in ("add", "sub"):
            out = max(out, max(aw, bw) + 1)
        elif op == "mul":
            out = max(out, aw + bw)
        else:
            out = max(out, aw, bw, 1)
        a, aw, _ = self._extend(a, aw, asg, out, asg)
        b, bw, _ = self._extend(b, bw, bsg, out, bsg)
        ssa = self.tmp()
        self.lines.append(
            f"  {ssa} = pyc.{op} {a}, {b} : i{out}, i{out} -> i{out}")
        rs = s if op in ("add", "sub", "and", "or", "xor") else (
            ta.kind == "sint" if op == "mul" else False)
        return self._extend(ssa, out, rs, w, signed)

    def _resolve_cmp(self, e: Expr, w, signed) -> tuple:
        op = e.op
        if e.args[1] is None or e.args[0] is None:
            raise LowerError(
                f"prim {e.op} has None arg: args={[str(a)[:40] for a in e.args]}")
        if e.args[0] is None or e.args[1] is None:
            raise LowerError(f"prim {e.op} None arg: " + str(e)[:80])
        ta, tb = expr_type(e.args[0], self.env), expr_type(e.args[1], self.env)
        s = (ta.kind == "sint") or (tb.kind == "sint")
        out = max(max(ta.width, 0), max(tb.width, 0), 1)
        a, aw, asg = self._resolve_value(e.args[0], None, None)
        b, bw, bsg = self._resolve_value(e.args[1], None, None)
        a, _aw3, _ = self._extend(a, aw, asg, out, asg)
        b, _bw3, _ = self._extend(b, bw, bsg, out, bsg)
        ca, cb = self.const_val.get(a), self.const_val.get(b)
        res = None
        if a == b:                             # a value equals itself
            res = op in ("eq", "leq", "geq")
        elif ca is not None and cb is not None and ca[1] == out == cb[1]:
            va, vb = ca[0], cb[0]
            if s and (va >> (out - 1)) & 1:   # two's complement (out == 1: sign bit only)
                va -= 1 << out
            if s and (vb >> (out - 1)) & 1:
                vb -= 1 << out
            res = {"eq": va == vb, "neq": va != vb, "lt": va < vb,
                   "leq": va <= vb, "gt": va > vb, "geq": va >= vb}[op]
        if res is not None:
            return self._extend(self._const(int(res), 1), 1, False, w, signed)
        if op == "eq":
            ssa = self.tmp()
            self.lines.append(f"  {ssa} = pyc.eq {a}, {b} : i{out}, i{out} -> i1")
        elif op == "neq":
            q = self.tmp()
            self.lines.append(f"  {q} = pyc.eq {a}, {b} : i{out}, i{out} -> i1")
            ssa = self.tmp()
            self.lines.append(f"  {ssa} = pyc.not {q} : i1")
        else:
            base = "slt" if s else "ult"
            if op == "lt":
                ssa = self.tmp()
                self.lines.append(f"  {ssa} = pyc.{base} {a}, {b} : i{out}, i{out} -> i1")
            elif op == "leq":
                q = self.tmp()
                self.lines.append(f"  {q} = pyc.{base} {b}, {a} : i{out}, i{out} -> i1")
                ssa = self.tmp()
                self.lines.append(f"  {ssa} = pyc.not {q} : i1")
            elif op == "gt":
                ssa = self.tmp()
                self.lines.append(f"  {ssa} = pyc.{base} {b}, {a} : i{out}, i{out} -> i1")
            else:
                q = self.tmp()
                self.lines.append(f"  {q} = pyc.{base} {a}, {b} : i{out}, i{out} -> i1")
                ssa = self.tmp()
                self.lines.append(f"  {ssa} = pyc.not {q} : i1")
        return self._extend(ssa, 1, False, w, signed)

    def _resolve_dynshift(self, e: Expr, w, signed) -> tuple:
        op = e.op
        if e.args[0] is None or e.args[1] is None:
            raise LowerError(f"prim {e.op} None arg: " + str(e)[:80])
        ta, tb = expr_type(e.args[0], self.env), expr_type(e.args[1], self.env)
        sa = ta.kind == "sint"
        x, xw, xs0 = self._resolve_value(e.args[0], None, None)
        x, xw, _ = self._extend(x, xw, xs0, ta.width, sa)
        amt, amw, _ = self._resolve_value(e.args[1], None, None)
        if op == "dshl":
            full = ta.width + (1 << min(max(tb.width, 0), 12)) - 1
            if full > MAX_WIDTH:
                raise LowerError(f"dshl width {full} > cap {MAX_WIDTH}")
            xe, _ew, _ = self._extend(x, xw, sa, full, False)
            ssa = self.tmp()
            self.lines.append(
                f"  {ssa} = pyc.shl {xe}, {amt} : i{full}, i{amw}")
            return self._extend(ssa, full, False, w, signed)
        ssa = self.tmp()
        self.lines.append(
            f"  {ssa} = pyc.{'ashr' if sa else 'lshr'} {x}, {amt} : i{xw}, i{amw}")
        return self._extend(ssa, xw, sa, w, signed)

    def _resolve_div(self, e: Expr, w, signed) -> tuple:
        op = e.op
        if e.args[0] is None or e.args[1] is None:
            raise LowerError(f"prim {e.op} None arg: " + str(e)[:80])
        ta, tb = expr_type(e.args[0], self.env), expr_type(e.args[1], self.env)
        s = (ta.kind == "sint") or (tb.kind == "sint")
        a, aw, asg = self._resolve_value(e.args[0], ta.width, s)
        b, bw, bsg = self._resolve_value(e.args[1], ta.width, s)
        a, _aw3, _ = self._extend(a, aw, asg, ta.width, asg)
        b, _bw3, _ = self._extend(b, bw, bsg, ta.width, bsg)
        pycop = (("sdiv" if s else "udiv") if op == "div"
                 else ("srem" if s else "urem"))
        ssa = self.tmp()
        self.lines.append(
            f"  {ssa} = pyc.{pycop} {a}, {b} : i{ta.width}, i{ta.width} -> i{ta.width}")
        outw = ta.width if op == "div" else min(ta.width, tb.width)
        ssa2, _ = self._trunc(ssa, ta.width, outw)
        return self._extend(ssa2, outw, s, w, signed)

    # ---------------- emit helpers ----------------
    def _emit_mux(self, sel: str, a: str, b: str, width: int) -> str:
        if a == b:  # identical arms: the select cannot matter
            return a
        ssa = self.tmp()
        self.lines.append(
            f"  {ssa} = pyc.mux {sel}, {a}, {b} : i1, i{width}, i{width} -> i{width}")
        return ssa

    def _extend(self, ssa, from_w, from_s, to_w, to_s):
        if to_w is None:
            return ssa, from_w, from_s
        if from_w is not None and from_w <= 0:
            # zero-width value: the extension is all-zeros of the target
            return self._const(0, max(to_w, 1)), max(to_w, 1), False
        if from_w == to_w:
            return ssa, to_w, from_s
        cv = self.const_val.get(ssa)
        if cv is not None and to_w >= 1 and cv[1] == from_w:
            # extending/truncating a known constant is still a constant (lets
            # zero-extended / sign-extended literals fold dead regs away)
            val = cv[0]
            if from_s and (val >> (from_w - 1)) & 1:
                val -= 1 << from_w
            return self._const(val, to_w), to_w, from_s
        if to_w > from_w:
            if from_s and from_w % 64 == 0:
                # pyc::cpp::sext<Out,In> with InWidth % 64 == 0 clobbers the
                # whole low word when the sign bit is set (topFill fills the
                # entire sign word): sign-extend via concat of the replicated
                # sign bit instead (extract+concat/mux are word-safe).
                grow = to_w - from_w
                sb = self.tmp()
                self.lines.append(
                    f"  {sb} = pyc.extract {ssa} {{lsb = {from_w - 1}}} : i{from_w} -> i1")
                if grow == 1:
                    s2 = self.tmp()
                    self.lines.append(
                        f"  {s2} = pyc.concat({sb}, {ssa}) : (i1, i{from_w}) -> i{to_w}")
                else:
                    ones = self._const((1 << grow) - 1, grow)
                    zeros = self._const(0, grow)
                    m = self.tmp()
                    self.lines.append(
                        f"  {m} = pyc.mux {sb}, {ones}, {zeros} : i1, i{grow}, i{grow} -> i{grow}")
                    s2 = self.tmp()
                    self.lines.append(
                        f"  {s2} = pyc.concat({m}, {ssa}) : (i{grow}, i{from_w}) -> i{to_w}")
                return s2, to_w, from_s
            op = "sext" if from_s else "zext"
            s2 = self.tmp()
            self.lines.append(f"  {s2} = pyc.{op} {ssa} : i{from_w} -> i{to_w}")
            return s2, to_w, from_s
        s2, _ = self._trunc(ssa, from_w, to_w)
        return s2, to_w, from_s

    def _trunc(self, ssa, from_w, to_w):
        if to_w >= from_w:
            return ssa, from_w
        s2 = self.tmp()
        self.lines.append(f"  {s2} = pyc.trunc {ssa} : i{from_w} -> i{to_w}")
        return s2, to_w


def sanitize_seg(seg: str, fixmap: dict) -> str:
    if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", seg):
        return seg
    fixed = fixmap.get(seg)
    if fixed is None:
        fixed = "f" + re.sub(r"[^A-Za-z0-9_]", "_", seg)
        fixmap[seg] = fixed
    return fixed


# ---------------------------------------------------------------------------
# Circuit-level driver
# ---------------------------------------------------------------------------

def reachable_modules(circuit: Circuit, top: str) -> list:
    seen, order = set(), []
    stack = [top]
    while stack:
        name = stack.pop(0)
        if name in seen:
            continue
        if name not in circuit.modules:
            raise LowerError(f"unknown module {name!r}")
        seen.add(name)
        order.append(name)
        stack.extend(_insts_in(circuit.modules[name].body))
    return order


def _insts_in(stmts) -> list:
    out = []
    for st in stmts:
        if isinstance(st, Inst):
            out.append(st.module)
        elif isinstance(st, When):
            out.extend(_insts_in(st.then))
            if st.els:
                out.extend(_insts_in(st.els))
    return out


def _plan_reset_variants(base_lowers, make_variant):
    """Close over the functions that need an i1-reset variant.

    An instance needs the child's variant when it drives a child reset port
    with real 1-bit data instead of a plain reset net.  A variant function
    hands its own i1 resets down, so the children it instantiates can need
    variants as well; iterate until the set stabilises.  `make_variant`
    builds and collects the variant ModuleLower for (module, reset leaves).

    The closure also runs through output ports: a variant that returns a
    reset-typed output as i1 (flush_rst_out_leaves) turns that net into data
    for the parent, whose consuming instances then need variants too.  Record
    the i1 outputs on the parent as soon as the callee variant exists so the
    next `_inst_variant_keys` pass sees them.
    """
    queue = [(ml, 0) for ml in base_lowers]
    variants = {}
    # parents that instantiate each module (base AND variant lowers): a
    # variant whose outputs just turned i1 changes what ITS parents see
    parents: dict = {}

    def _reg_parents(ml):
        for info in ml.inst_info.values():
            if not info["module"].ext:
                parents.setdefault(info["module"].name, []).append(ml)

    for ml in base_lowers:
        _reg_parents(ml)
    idx = 0
    while idx < len(queue):
        ml, pass_no = queue[idx]
        idx += 1
        changed = False
        for iname, info in ml.inst_info.items():
            sub = info["module"]
            if sub.ext:
                continue
            keys = ml._inst_variant_keys(info)
            if not keys:
                continue
            vk = (sub.name, keys)
            if vk in variants:
                v = variants[vk]
            else:
                v = make_variant(sub.name, keys)
                variants[vk] = v
                queue.append((v, 0))
                _reg_parents(v)
            ml.inst_variant[iname] = keys
            i1_outs = {lf.path for lf in info["out"]
                       if lf.path[1:] in v.flush_rst_out_leaves}
            if i1_outs and ml.variant_i1_outs.get(iname) != i1_outs:
                # A newly-visible i1 output can turn further reset inputs of
                # THIS module into data: rescan it after the current pass.
                ml.variant_i1_outs[iname] = i1_outs
                changed = True
        # ... and can turn one of THIS module's own reset-typed outputs into
        # i1 data, which its parents must see: rescan, then revisit parents.
        if ml._rescan_i1_outputs() and pass_no < 16:
            for pm in parents.get(ml.mod.name, ()):
                if not any(p is pm for p, _n in queue):
                    queue.append((pm, 0))
        if changed and pass_no < 16:
            queue.append((ml, pass_no + 1))
    return variants


def _ext_symbol(mod) -> str:
    name = mod.name
    if name.startswith("plusarg_reader"):
        fmt = mod.params.get("FORMAT", "")
        if "tilelink_timeout" in fmt:
            return "plusarg_tilelink_timeout"
        if "max_core_cycles" in fmt:
            return "plusarg_max_core_cycles"
        name = "plusarg_" + fmt
    s = re.sub(r"[^A-Za-z0-9_]", "_", name)
    if not re.match(r"^[A-Za-z_]", s):
        s = "ext_" + s
    return s


def _compute_clock_passthrough_and_domains(lowers: list, top: str) -> None:
    """Bottom-up clock passthrough + top-down clock domain equivalence.

    1. Bottom-up: for every module, record which output clock ports are pure
       passthroughs of an input clock port (or constant-0).  This allows
       parents to trace clocks across ClockGroupAggregator / ClockSinkDomain /
       FixedClockBroadcast without falling back to tie-offs.
    2. Top-down: propagate root clock domain IDs from `top` into every module.
       When multiple input clock ports of a module are proven to always carry
       the exact same single root clock domain (e.g. ExampleRocketSystem's
       io.aggregator_0..5.clock or CSRFile's clock & io.ungated_clock), unify
       them to one canonical !pyc.clock block argument so pycc's modular
       CheckClockDomainsPass sees no spurious cross-domain paths.
    """
    ml_by_name = {ml.mod.name: ml for ml in lowers}
    passthrough_by_mod: dict = {}

    # 1. Bottom-up passthrough summary
    for ml in reversed(lowers):
        ml.clock_passthrough_by_mod = passthrough_by_mod
        pmap: dict = {}
        if ml.mod.ext:
            # An extmodule's clock output (e.g. EICG_wrapper.out, a gated
            # clock) is a real net produced by the instance, NOT a
            # pass-through of its input: the gate can stop the clock, so the
            # consumers must be driven by the instance's SSA result rather
            # than by the ungated parent clock.  Leave the map empty so the
            # exact resolver reports "approx" for it and _clockish_value
            # falls through to the instance-output branch.  Domain analysis
            # still attributes it to the module's primary clock domain below.
            passthrough_by_mod[ml.mod.name] = pmap
            continue
        for p in ml.mod.ports:
            for lf in ml.port_leaves(p):
                if lf.kind != "clock" or lf.is_input:
                    continue
                kind, tlf = ml._resolve_clock_leaf_raw(lf, set())
                if kind == "leaf" and tlf is not None:
                    pmap[lf.key()] = tlf.key()
                elif kind == "const0":
                    pmap[lf.key()] = "__const0__"
        passthrough_by_mod[ml.mod.name] = pmap

    # 2. Top-down root clock domain propagation
    domains: dict = {ml.mod.name: {} for ml in lowers}
    top_ml = ml_by_name[top]
    for p in top_ml.mod.ports:
        for lf in top_ml.port_leaves(p):
            if lf.kind == "clock" and lf.is_input:
                domains[top][lf.key()] = {lf.key()}

    changed = True
    while changed:
        changed = False
        for ml in lowers:
            my_doms = domains[ml.mod.name]
            for _iname, info in ml.inst_info.items():
                child_name = info["module"].name
                if child_name not in domains:
                    continue
                c_doms = domains[child_name]
                for lf in info["in"]:
                    if lf.kind != "clock":
                        continue
                    c_key = lf.path[1:] if lf.path.startswith(".") else lf.path
                    kind, tlf = ml._resolve_clock_leaf_raw(lf, set())
                    if kind == "leaf" and tlf is not None:
                        src_set = my_doms.get(tlf.key(), set())
                    elif kind == "const0":
                        src_set = {"__const0__"}
                    else:
                        if ml.clock_leaf is not None and my_doms.get(ml.clock_leaf.key()):
                            src_set = my_doms[ml.clock_leaf.key()]
                        else:
                            src_set = {f"__approx_{ml.mod.name}_{lf.key()}"}
                    if not src_set:
                        continue
                    dst = c_doms.setdefault(c_key, set())
                    before = len(dst)
                    dst.update(src_set)
                    if len(dst) != before:
                        changed = True

    # 3. Canonicalize equivalent input clock ports per module
    for ml in lowers:
        in_clks = [lf for p in ml.mod.ports for lf in ml.port_leaves(p)
                   if lf.kind == "clock" and lf.is_input]
        groups: dict = {}
        for lf in in_clks:
            ds = domains[ml.mod.name].get(lf.key(), set())
            real_ds = {x for x in ds if x != "__const0__"}
            if len(real_ds) == 1:
                d = next(iter(real_ds))
                groups.setdefault(d, []).append(lf)
        ml.clock_canon = {}
        for _d, members in groups.items():
            canon = ml.clock_leaf if (ml.clock_leaf in members) else members[0]
            for m in members:
                ml.clock_canon[m.key()] = canon
        if ml.clock_leaf is not None:
            ml.primary_clock_leaf = ml.clock_leaf
        elif len(groups) == 1:
            members = next(iter(groups.values()))
            ml.primary_clock_leaf = members[0]
        elif len(in_clks) == 1:
            ml.primary_clock_leaf = in_clks[0]


def _strip_clock_type(t: FirType) -> "FirType | None":
    if t.kind == "clock":
        return None
    if t.kind == "bundle":
        kept = []
        for n, fl, ft in t.fields:
            st = _strip_clock_type(ft)
            if st is not None:
                kept.append((n, fl, st))
        if t.fields and not kept:
            return None
        return FirType(kind="bundle", fields=kept)
    if t.kind == "vector":
        se = _strip_clock_type(t.elem)
        if se is None:
            return None
        return FirType(kind="vector", elem=se, size=t.size)
    return copy.deepcopy(t)


def _static_ref_path(e: Expr):
    """If `e` is a static ref/subfield/subindex chain, return (root, path)."""
    parts = []
    cur = e
    while cur is not None:
        if cur.kind == "ref":
            parts.reverse()
            return cur.name, "".join(parts)
        if cur.kind == "subfield":
            parts.append("." + cur.name)
            cur = cur.base
        elif cur.kind == "subindex":
            parts.append(f"[{cur.idx}]")
            cur = cur.base
        else:
            return None, None
    return None, None


def _build_path_expr(root: str, lpath: str) -> Expr:
    e = Expr(kind="ref", name=root)
    for fname, idx in re.findall(r"\.([A-Za-z0-9_$]+)|\[(\d+)\]", lpath):
        if fname:
            e = Expr(kind="subfield", base=e, name=fname)
        else:
            e = Expr(kind="subindex", base=e, idx=int(idx))
    return e


def _expose_extmodules(circuit: Circuit, top: str, expose_names: set,
                       note=lambda k, d: None) -> Circuit:
    """Lift matching extmodule instances to top-level ports (AST transform).

    For each reachable module M that instantiates an extmodule matching
    `expose_names` (by module name or defname):
      - Remove the extmodule `Inst` and any connects to its stripped Clock
        ports;
      - Add an `output <inst_name> : <flipped_bundle>` port on M so every
        existing `<inst_name>.<port>` reference in M stays valid unchanged
        (extmodule inputs become M outputs; extmodule outputs become M inputs);
      - Propagate lifted ports recursively up to `top` so the testbench can
        directly drive/observe the external bridge (e.g. SimDTM) without
        editing the FIRRTL file.
    """
    if not expose_names:
        return circuit
    order = reachable_modules(circuit, top)
    new_mods = dict(circuit.modules)
    lifted_by_mod: dict = {}  # mod_name -> [(port_name, FirType)]

    def _matches(ext_mod: Module) -> bool:
        if not ext_mod.ext:
            return False
        return (ext_mod.name in expose_names
                or getattr(ext_mod, "defname", "") in expose_names)

    def _filter_stmts(stmts, drop_insts: set, drop_clk_refs: set) -> list:
        out = []
        for s in stmts:
            if isinstance(s, Inst) and s.name in drop_insts:
                continue
            if isinstance(s, Connect):
                lr, lp = _static_ref_path(s.lhs)
                rr, rp = _static_ref_path(s.rhs)
                if (lr, lp) in drop_clk_refs or (rr, rp) in drop_clk_refs:
                    continue
            elif isinstance(s, Invalidate):
                er, ep = _static_ref_path(s.expr)
                if (er, ep) in drop_clk_refs:
                    continue
            elif isinstance(s, When):
                ns = When(
                    cond=s.cond,
                    then=_filter_stmts(s.then, drop_insts, drop_clk_refs),
                    els=(_filter_stmts(s.els, drop_insts, drop_clk_refs)
                         if s.els is not None else None),
                    loc=s.loc,
                )
                out.append(ns)
                continue
            out.append(s)
        return out

    # Bottom-up so lifted ports from child modules propagate cleanly to parents.
    for mname in reversed(order):
        mod = new_mods[mname]
        if mod.ext:
            continue
        insts = _insts_in(mod.body)
        direct_lifted = []   # [(iname, ext_mod)]
        child_lifted = []    # [(inst, [(child_pname, child_ptype)])]
        # collect (instance_name, module_name) pairs incl. those nested in when
        inst_pairs = []
        stack = list(mod.body)
        while stack:
            st = stack.pop()
            if isinstance(st, Inst):
                inst_pairs.append((st.name, st.module))
            elif isinstance(st, When):
                stack.extend(st.then)
                if st.els:
                    stack.extend(st.els)

        for iname, imod in inst_pairs:
            cmod = new_mods.get(imod)
            if cmod is None:
                continue
            if _matches(cmod):
                direct_lifted.append((iname, cmod))
            elif imod in lifted_by_mod:
                child_lifted.append((iname, lifted_by_mod[imod]))
        if not direct_lifted and not child_lifted:
            continue

        mcopy = copy.copy(mod)
        mcopy.ports = list(mod.ports)
        mcopy.body = list(mod.body)
        used_names = {p.name for p in mcopy.ports}
        drop_insts: set = set()
        drop_clk_refs: set = set()
        my_lifted = []

        for iname, ext_mod in direct_lifted:
            fields = []
            for p in ext_mod.ports:
                for lpath, lt, _fl in p.type.leaves():
                    if lt.kind == "clock":
                        drop_clk_refs.add((iname, f".{p.name}{lpath}"))
                st = _strip_clock_type(p.type)
                if st is not None:
                    fields.append((p.name, p.direction == "output", st))
            ltype = FirType(kind="bundle", fields=fields)
            drop_insts.add(iname)
            mcopy.ports.append(Port(direction="output", name=iname, type=ltype))
            used_names.add(iname)
            my_lifted.append((iname, ltype))
            note("expose_ext", f"{mname}.{iname} ({ext_mod.name}) lifted to ports")

        if drop_insts or drop_clk_refs:
            mcopy.body = _filter_stmts(mcopy.body, drop_insts, drop_clk_refs)

        for cname, clist in child_lifted:
            for cpname, cptype in clist:
                base = f"{cname}_{cpname}"
                pname = base
                k = 2
                while pname in used_names:
                    pname = f"{base}_{k}"
                    k += 1
                used_names.add(pname)
                ptype_copy = copy.deepcopy(cptype)
                mcopy.ports.append(Port(direction="output", name=pname, type=ptype_copy))
                for lpath, _lt, flipped in ptype_copy.leaves():
                    pexpr = _build_path_expr(pname, lpath)
                    cexpr = _build_path_expr(cname, f".{cpname}{lpath}")
                    if flipped:
                        mcopy.body.append(Connect(lhs=cexpr, rhs=pexpr))
                    else:
                        mcopy.body.append(Connect(lhs=pexpr, rhs=cexpr))
                my_lifted.append((pname, ptype_copy))

        new_mods[mname] = mcopy
        lifted_by_mod[mname] = my_lifted

    return Circuit(name=circuit.name, modules=new_mods)


def lower_circuit(circuit: Circuit, top: str, note=lambda k, d: None,
                  orphan_width_fallback = None,
                  stub_oversized_mems: bool = False,
                  mem_reg_bank_cap: int = MAX_BANK_DEPTH,
                  probe_names: str = "",
                  stub_extmodules: bool = False,
                  keep_extmodules: tuple = (),
                  ext_registered: tuple = (),
                  expose_ext=()) -> str:
    expose_set = {x.strip() for x in (expose_ext or ()) if x and x.strip()}
    if expose_set:
        circuit = _expose_extmodules(circuit, top, expose_set, note=note)
    order = reachable_modules(circuit, top)
    used_symbols = set()
    symbols = {}
    for name in order:
        mod = circuit.modules[name]
        s = re.sub(r"[^A-Za-z0-9_]", "_", mod.name)
        if not re.match(r"^[A-Za-z_]", s):
            s = "m_" + s
        base, k = s, 2
        while s in used_symbols:
            s = f"{base}_{k}"
            k += 1
        used_symbols.add(s)
        symbols[name] = s
    lines = [f"module attributes {{pyc.top = @{symbols[top]}, "
             f"pyc.frontend.contract = \"pycircuit\"}} {{"]
    global ORPHAN_FB
    ORPHAN_FB = True if orphan_width_fallback is None else orphan_width_fallback
    lowered_any = True
    base_lowers = []
    for name in order:
        ml = ModuleLower(circuit, circuit.modules[name], symbols[name],
                         note=note, stub_oversized_mems=stub_oversized_mems,
                         mem_reg_bank_cap=mem_reg_bank_cap,
                         probe_names=probe_names,
                         stub_extmodules=stub_extmodules,
                         keep_extmodules=keep_extmodules)
        ml.child_symbols = symbols
        base_lowers.append(ml)
    # bottom-up: infer children first so their bare-port widths are known
    # before parents resolve instance connections
    for ml in reversed(base_lowers):
        ml.collect()
        ml._infer_widths()

    variant_symbols = {}

    def _make_variant(name: str, keys) -> ModuleLower:
        mod = circuit.modules[name]
        sym = symbols[name] + "_rst_i1"
        primary = reset_port_name(mod)
        if not (primary is not None and keys == frozenset({primary})):
            sym += "_" + "_".join(re.sub(r"[^A-Za-z0-9_]", "_", k)
                                   for k in sorted(keys))
        while sym in used_symbols:
            sym += "_"
        used_symbols.add(sym)
        variant_symbols[(name, keys)] = sym
        v = ModuleLower(circuit, mod, sym,
                        note=note, stub_oversized_mems=stub_oversized_mems,
                        mem_reg_bank_cap=mem_reg_bank_cap,
                        probe_names=probe_names,
                        stub_extmodules=stub_extmodules)
        v.flush_rst = True
        v.flush_rst_keys = keys
        v.child_symbols = symbols
        v.collect()
        v._setup_flush_rst()
        v._infer_widths()
        return v

    variants = _plan_reset_variants(base_lowers, _make_variant)
    lowers = base_lowers + list(variants.values())
    # (module, reset keys) -> variant ModuleLower.  At emit time a parent
    # asks the callee variant which of its outputs are i1 data so the
    # pyc.instance result types agree with the callee's signature even when
    # the planner's variant_i1_outs snapshot is stale.
    variant_lowers = {k: v for k, v in variants.items()}
    for ml in lowers:
        ml.variant_symbols = variant_symbols
        ml.variant_lowers = variant_lowers
    if variant_symbols:
        note("stats", f"flush_rst_variants={len(variant_symbols)}")

    hint_map = {}
    for _round in range(8):
        changed = False
        for ml in lowers:
            ml.apply_port_width_hints(hint_map, ml.mod.name)
        for ml in lowers:
            ml._infer_widths()
        for ml in lowers:
            before = set(hint_map.items())
            ml.refresh_inst_hints()
            for key, w in ml.inst_width_hints.items():
                cur = hint_map.get(key)
                if cur is None or w > cur:
                    hint_map[key] = w
                    changed = True
            if set(hint_map.items()) != before:
                changed = True
        if not changed:
            break
    for ml in lowers:
        ml._fb_on = True
        try:
            ml.default_unresolved_widths()
        except LowerError as exc:
            # record as emit_error; module will be stubbed below
            pass  # handled at emit time
    # emit-time leaf width sync: leaf.width was copied from the type at
    # creation; by now all inference (child, hint, LB) has patched the types
    # -- re-read the final type width into every leaf
    for ml in lowers:
        ml.sync_leaf_widths_from_types()
    _compute_clock_passthrough_and_domains(lowers, top)
    for ml in lowers:
        for iname, info in ml.inst_info.items():
            keys = ml._inst_variant_keys(info)
            if not keys or (info["module"].name, keys) not in variants:
                continue
            ml.inst_variant[iname] = keys
            for lf in info["in"]:
                if lf.kind in ("reset", "asyncreset") \
                        and lf.path[1:] in keys:
                    ml.inst_i1_reset.add(lf.key())
    stats_total = {}
    emit_errors = []
    ext_emitted = set()
    for ml in lowers:
        if ml._ext_stubbed(ml.mod) or not ml.mod.ext:
            continue
        sym = _ext_symbol(ml.mod)
        if sym in ext_emitted:
            continue
        ext_emitted.add(sym)
        in_lf = []
        out_lf = []
        for pml in lowers:
            for info in pml.inst_info.values():
                if info["module"] is ml.mod:
                    in_lf, out_lf = info["in"], info["out"]
                    break
            if in_lf or out_lf:
                break
        if not in_lf and not out_lf:
            continue
        def _pn(path):
            return path.lstrip(".").replace(".", "_") if path else "port"
        arg_names = ", ".join(f'"{_pn(lf.path)}"' for lf in in_lf)
        res_names = ", ".join(f'"{_pn(lf.path)}"' for lf in out_lf)
        in_tys = ", ".join(lf.pyctype() for lf in in_lf)
        out_tys = ", ".join(lf.pyctype() for lf in out_lf)
        out_sig = out_tys if len(out_lf) == 1 else f"({out_tys})"
        cut = ""
        if ml.mod.name in ext_registered or sym in ext_registered:
            all_out = ", ".join(f'"{_pn(lf.path)}"' for lf in out_lf)
            cut = (", comb_cut = {"
                   + ", ".join(f'"{_pn(lf.path)}" = [{all_out}]' for lf in in_lf)
                   + "}")
        lines.append(
            f"  pyc.ext_module @{sym} {{arg_names = [{arg_names}], "
            f"result_names = [{res_names}]{cut}}} : ({in_tys}) -> {out_sig}")
    for ml in lowers:
        if ml.mod.ext:
            continue
        try:
            lines.append(ml.emit().rstrip("\n"))
        except LowerError as exc:
            emit_errors.append((ml.mod.name, str(exc)[:160]))
            # build stub from the PARENT's inst_info (guaranteed correct count)
            _sa, _sr = [], []
            for _pm2 in lowers:
                for _ii in _pm2.inst_info.values():
                    if _ii["module"] is ml.mod:
                        _sa, _sr = _ii["in"], _ii["out"]
                        break
                if _sa:
                    break
            if _sa:
                a_strs = []
                for lf in _sa:
                    try:
                        t = ("i1" if ml.flush_rst and lf.path
                             and lf.path[1:] in ml.flush_rst_keys
                             else lf.pyctype())
                    except Exception:
                        t = "i1"
                    a_strs.append(f"%arg{len(a_strs)}: {t}")
                r_strs = []
                for lf in _sr:
                    try:
                        r_strs.append(lf.pyctype())
                    except Exception:
                        r_strs.append("i1")
                an = [f"arg{i}" for i in range(len(_sa))]
                an += ["pyc_clk", "pyc_rst"]
                rn = [f"res{i}" for i in range(len(r_strs))]
                full_metrics = ('{\\22source_loc\\22:0,\\22ast_node_count\\22:0,'
                                '\\22collection_count\\22:0,\\22collection_instance_count\\22:0,'
                                '\\22estimated_inline_cost\\22:0,\\22hardware_call_count\\22:0,'
                                '\\22instance_count\\22:0,\\22loop_count\\22:0,'
                                '\\22module_call_count\\22:0,'
                                '\\22module_family_collection_count\\22:0,'
                                '\\22repeat_pressure\\22:0,\\22repeated_body_clusters\\22:[],'
                                '\\22state_alloc_count\\22:0,\\22state_call_count\\22:0}')
                # add the 2 tieoff args (pyc_clk + pyc_rst) to match the
                # child's sig which always has these trailing args
                n = len(a_strs)
                a_strs.append(f"%arg{n}: !pyc.clock")
                a_strs.append(f"%arg{n + 1}: !pyc.reset")
                a_s = ", ".join(a_strs)
                ret = (f" -> {r_strs[0]}" if len(r_strs) == 1
                       else (f" -> ({', '.join(r_strs)})" if r_strs else ""))
                body_lines = []
                ret_vals = []
                for i, t in enumerate(r_strs):
                    body_lines.append(f"    %r{i} = pyc.constant 0 : {t}")
                    ret_vals.append(f"%r{i}")
                if ret_vals:
                    ret_stmt = (f"    return {', '.join(ret_vals)} : "
                                + ", ".join(r_strs))
                else:
                    ret_stmt = "    return"
                lines.append(
                    f"  func.func @{ml.symbol}({a_s}){ret} attributes {{"
                    f"arg_names = [{', '.join(chr(34) + x + chr(34) for x in an)}], "
                    f"result_names = [{', '.join(chr(34) + x + chr(34) for x in rn)}], "
                    f"pyc.kind = \"module\", pyc.inline = \"false\", "
                    f"pyc.params = \"{{}}\", pyc.base = \"{ml.symbol}\", "
                    f"pyc.struct.metrics = \"{full_metrics}\", pyc.struct.collections = \"[]\" "
                    f"}} {{\n" + "\n".join(body_lines) + "\n" + ret_stmt + "\n  }")
            else:
                lines.append(f"  func.func @{ml.symbol}() attributes {{arg_names = [], result_names = [], pyc.kind = \"module\", pyc.inline = \"false\", pyc.params = \"{{}}\", pyc.base = \"{ml.symbol}\", pyc.struct.metrics = \"{{}}\", pyc.struct.collections = \"[]\"}} {{\n    return\n  }}")
        for k, v in ml.stats.items():
            stats_total[k] = stats_total.get(k, 0) + v
    lines.append("}  // end of circuit")
    for k, v in stats_total.items():
        if v:
            note("stats", f"{k}={v}")
    for mname, msg in emit_errors:
        note("emit_error", f"{mname}: {msg}")
    return "\n".join(lines) + "\n"
