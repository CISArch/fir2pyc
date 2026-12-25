# FIRRTL-dialect front end

The front end of fir2pyc: take the FIRRTL dialect MLIR that CIRCT emits,
rebuild the AST defined in `fir2pyc.ast`, and reuse the existing lowering
pipeline unchanged. `emit` on a `.fir` file runs firtool first to produce
this MLIR.

Input is FIRRTL 3.3.0 (`/tmp/rocket_3.3.0.fir`, 555 modules). A FIRRTL 1.1.0
file also goes through firtool 1.62 and fir2pyc, as long as the front end
absorbs the 1.x spellings that differ from 2+; see "Legacy FIRRTL 1.x input".

    .fir --firtool--> generic FIR dialect MLIR --firdump--> JSON --loader--> AST --> pyc MLIR

## Legacy FIRRTL 1.x input

The rocket-chip used by the ESSENT demo (3aa01f8, Chisel 3.5.6) emits FIRRTL
1.1.0, and firtool 1.62 still reads it.  Two spellings need care:

- **Literal sub-access index.**  1.x writes a constant vector index as a
  sub-access, `v[UInt<1>("h0")]`; 2+ writes `v[0]`.  `to_ast._h_subaccess`
  folds a literal in-range index into a `subindex`, because the lowering
  (`_lhs_leaf_list`) expects every dynamic index to precede the static links of
  an access chain; `sectored_entries[<const>][0].valid[idx] <= ...` otherwise
  fails with `bad index [0] at sectored_entries[0].valid`.  An index past the
  end of the vector stays a sub-access.  (The pre-firtool text parser used to
  do this folding; the dialect front end lost it.)
- **Integer literals.**  `UInt<W>("h..")` is required by a 1.x header, and
  firtool rejects the radix form `0h..` there (and the string form from 3.0 on).
  A literal rewrite on the `.fir` text has to keep the spelling of the file it
  edits.

The full ESSENT DefaultConfig (275,367 lines, FIRRTL 1.1.0) emits unmodified
and yields byte-identical MLIR to the same file with every constant index
rewritten to a static one.  Tests: `tests/test_const_subaccess.py`.

## Parser strategy

No hand-written MLIR parser. Parsing is done in Python by the CIRCT bindings:

    pip install circt==1.62.0

`circt.ir.Module.parse(text)` with `Context.allow_unregistered_dialects = True`
parses the **generic** form into real MLIR objects (operations, regions,
blocks, block arguments, attributes, types). Measured on the 94 MB 3.3.0 dump:
read plus parse 3.9 s, recursive walk 13.8 s, 564,490 ops, 555 modules, and the
op histogram matches the C++ MLIR parser run exactly.

Limits: the wheel ships no FIRRTL dialect, so the pretty (custom-syntax) form
cannot be parsed; input must be `--mlir-print-op-generic`. Operations are
generic `Operation` objects (read `operation.name`, `operands`, `results`,
`attributes`; no typed accessors), and types are only available as printed
strings. The wheel version must match firtool (1.62 here).

## Generic form notes

| | pretty | generic |
| --- | --- | --- |
| fields | `%io[q]` | `{fieldIndex = 1 : i32}` |
| ports | `@M(in %clock: ..., out %io: ...)` | `^bb0(%arg0: ...)` plus `portNames` / `portDirections` |
| multi result | `%w_data, %w_port = ...` | `%1:2 = ...`, used as `%1#0` |
| names | `interesting_name` | `name = "x", nameKind = #firrtl<name_kind interesting_name>` |

`portDirections` is a bit mask: bit i set means port i is an output
(`-4 : i3` for clock/reset/io, `-32 : i6` for five inputs plus one output).

Field names are recovered from the operand's bundle type via `fieldIndex`.

## Modules

| File | Role |
| --- | --- |
| `src/fir2pyc/firdialect/walk.py` | circt bindings walk to `CircuitDecl` |
| `src/fir2pyc/firdialect/ir.py` | dialect-level IR (ops, types, modules) |
| `src/fir2pyc/firdialect/to_ast.py` | `CircuitDecl` to `ast.Circuit` |
| `src/fir2pyc/fir_to_ast.py` | `.fir` -> firtool -> `CircuitDecl` -> `ast.Circuit` |
| `src/fir2pyc/cli.py` | `emit` (with firtool) and `emit-mlir` subcommands |

## Op whitelist policy

Translation is allow-list only. `to_ast.py` holds one handler per supported
`firrtl.*` / `chirrtl.*` op. Any other op raises `UnsupportedOpError` with
source location, op name and text, and nothing is emitted. Ops are added one at
a time from those errors, each with a test.

Ops without hardware meaning (`firrtl.assert`, `firrtl.printf`,
`firrtl.skip`, `firrtl.attach`) are explicit no-ops rather than a catch-all.

## Stages

- M0: toolchain. `walk.py` turns the generic form into `CircuitDecl` via the
  circt bindings, CLI wired; acceptance is a byte-identical `pycc --emit=cpp`
  for one module.
- M1: byte-identical C++ for the 16 fixtures; whitelist filled op by op.
- M2: every leaf module of a real design passes `fir2pyc check`.
- M3: full top level: Rocket TestHarness through C++ and Verilog.

## Known differences from the textual front end

- `reset => (const 0, self)` arrives as a plain `firrtl.reg`; firtool has
  already normalised the "never resets" idiom away, so its init expression is
  gone. Both front ends now lower bare registers the same way: an
  unconditional (or reset-reading) bare register tracks next and never
  resets; other conditional ones keep the power-up-0 init.
- `firrtl.invalidvalue` is a value, not a statement.
- Width inference is unchanged: bare `!firrtl.uint` means "unknown".
