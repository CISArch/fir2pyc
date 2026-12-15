"""Token-aware rewriting of FIRRTL literal lexemes in source text.

A literal is matched and replaced only as a whole token: identifiers, comments
and the inner substring of a longer literal are never touched.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_TOKEN_RE = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<escname>`[^`\n]+`)
  | (?P<str>"[^"]*")
  | (?P<hexnum>0[hbod][0-9a-fA-F_]+)
  | (?P<num>\d+)
  | (?P<id>[A-Za-z_][\w$]*)
  | (?P<sym><=|<-|<|>|\{|\}|\[|\]|\(|\)|,|:|=|@|\.)
    """,
    re.X,
)


class FirTokenizeError(Exception):
    """Text that the FIRRTL tokenizer cannot lex."""


def _tokenize(text: str, where: str) -> list:
    """[(kind, value, start, end)] - start/end are char offsets in text."""
    toks = []
    pos = 0
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if not m:
            raise FirTokenizeError(
                f"{where}: cannot tokenize at {text[pos:pos+20]!r}")
        pos = m.end()
        if m.lastgroup == "ws":
            continue
        toks.append((m.lastgroup, m.group(), m.start(), m.end()))
    toks.append(("eof", "", len(text), len(text)))
    return toks


_RADIX = {"h": 16, "b": 2, "o": 8, "d": 10}

# NEW may widen/retype the enclosing typed literal: UInt<32>("h80000000").
_TYPED_NEW_RE = re.compile(
    r"^(?P<kind>UInt|SInt)<(?P<width>\d+)>\s*\(\s*(?P<lit>[^()\s]+)\s*\)$")

# A ';' outside a string or escaped name starts a comment.
_COMMENT_RE = re.compile(r'"[^"\n]*"|\x60[^\x60\n]*\x60|;')


class LiteralRewriteError(Exception):
    """Malformed --rewrite-literal specification."""


@dataclass
class LiteralRule:
    """One OLD=NEW substitution rule and its match statistics."""

    spec: str
    old_text: str
    new_text: str
    old_key: tuple
    new_key: tuple
    new_kind: str = ""
    new_width: int = 0
    hits: int = 0
    overflow_warned: bool = False

    @property
    def typed(self) -> bool:
        return bool(self.new_kind)


def _canon_literal(text: str):
    """(base letter, significant digits) for a FIRRTL literal, else None."""
    t = text.strip()
    if len(t) >= 2 and t[0] == '"' and t[-1] == '"':
        t = t[1:-1].strip()
    if not t:
        return None
    if len(t) >= 2 and t[0] in _RADIX:
        base, digits = t[0], t[1:]
    elif len(t) > 2 and t[0] == "0" and t[1] in _RADIX:
        base, digits = t[1], t[2:]
    elif t.isdigit():
        base, digits = "d", t
    else:
        return None
    digits = digits.replace("_", "").lower()
    if not digits:
        return None
    try:
        int(digits, _RADIX[base])
    except ValueError:
        return None
    return (base, digits.lstrip("0") or "0")


def _render_literal(key: tuple, quoted: bool) -> str:
    """Source text for a canonical literal, in the matched token's style."""
    base, digits = key
    if quoted:  # FIRRTL 1.x string literals carry the base letter
        return '"' + base + digits + '"'
    return digits if base == "d" else "0" + base + digits


def _literal_key(toks, i: int):
    """(canonical key, quoted) when token i is a value literal, else None."""
    kind, val = toks[i][0], toks[i][1]
    if kind == "hexnum":
        return _canon_literal(val), False
    if kind == "str":
        return _canon_literal(val[1:-1]), True
    if kind != "num":
        return None
    prev = toks[i - 1][:2] if i else None
    nxt = toks[i + 1][:2] if i + 1 < len(toks) else None
    # widths (UInt<8>), vector sizes / indices (x[3]) and bundle field names
    # ({ 0 : T }) are not value literals.
    if prev in (("sym", "<"), ("sym", "[")):
        return None
    if nxt in (("sym", ">"), ("sym", "]"), ("sym", ":")):
        return None
    return _canon_literal(val), False


def _enclosing_typed(toks, i: int):
    """(kind, width, start_tok, end_tok) of the typed literal around token i."""
    if i < 5 or i + 1 >= len(toks):
        return None
    if toks[i - 1][:2] != ("sym", "(") or toks[i + 1][:2] != ("sym", ")"):
        return None
    if toks[i - 2][:2] != ("sym", ">") or toks[i - 3][0] != "num":
        return None
    if toks[i - 4][:2] != ("sym", "<"):
        return None
    kind = toks[i - 5][1]
    if kind not in ("UInt", "SInt"):
        return None
    return kind, int(toks[i - 3][1]), i - 5, i + 1


def _code_end(line: str) -> int:
    """Index where the statement ends and a ';' comment begins."""
    for m in _COMMENT_RE.finditer(line):
        if m.group() == ";":
            return m.start()
    return len(line)


def _line_edits(code: str, by_key: dict, warn):
    """[(start, end, text)] replacements for one statement line.

    Raises FirTokenizeError for text the FIRRTL tokenizer cannot lex.
    """
    toks = [t for t in _tokenize(code, "<rewrite>") if t[0] != "eof"]
    edits = []
    for i in range(len(toks)):
        hit = _literal_key(toks, i)
        if hit is None:
            continue
        key, quoted = hit
        rule = by_key.get(key)
        if rule is None:
            continue
        start, end = toks[i][2], toks[i][3]
        typed = _enclosing_typed(toks, i)
        if rule.typed and typed is not None:
            start, end = toks[typed[2]][2], toks[typed[3]][3]
            replacement = rule.new_text
        else:
            replacement = _render_literal(rule.new_key, quoted)
            if not rule.typed and typed is not None:
                kind, width = typed[0], typed[1]
                value = int(rule.new_key[1], _RADIX[rule.new_key[0]])
                if value >> width and not rule.overflow_warned:
                    rule.overflow_warned = True
                    if warn:
                        warn(f"--rewrite-literal: {rule.spec} yields "
                             f"0x{value:x} which does not fit {kind}<{width}>; "
                             f"use a typed NEW such as {kind}<{value.bit_length()}>"
                             f'("h{value:x}")')
        edits.append((start, end, replacement))
        rule.hits += 1
    return edits


def rewrite_literals(text: str, rules, warn=None) -> str:
    """Apply `rules` to whole literal tokens; hit counts land in the rules.

    Matching is per token lexeme, so h1f, "h1f" and 0h1f are one literal while
    h1 does not match inside h1f.  Comments and identifiers are left alone.
    """
    by_key = {}
    for rule in rules:
        by_key.setdefault(rule.old_key, rule)
    out = []
    skipped = 0
    for line in text.splitlines(keepends=True):
        end = _code_end(line)
        code, tail = line[:end], line[end:]
        try:
            edits = _line_edits(code, by_key, warn)
        except FirTokenizeError:
            skipped += 1  # unlexable line: leave it to the parser
            edits = []
        if not edits:
            out.append(line)
            continue
        chunks = []
        pos = 0
        for start, stop, replacement in sorted(edits):
            chunks.append(code[pos:start])
            chunks.append(replacement)
            pos = stop
        chunks.append(code[pos:])
        out.append("".join(chunks) + tail)
    if skipped and warn:
        warn(f"--rewrite-literal: {skipped} line(s) could not be tokenized and "
             f"were left unchanged")
    return "".join(out)


def parse_rules(specs) -> list:
    """Turn ['OLD=NEW', ...] into validated LiteralRule objects."""
    rules = []
    seen = {}
    for spec in specs:
        old_text, sep, new_text = spec.partition("=")
        if not sep:
            raise LiteralRewriteError(
                f"--rewrite-literal expects OLD=NEW, got {spec!r}")
        old_text, new_text = old_text.strip(), new_text.strip()
        if not old_text:
            raise LiteralRewriteError(
                f"--rewrite-literal: empty OLD in {spec!r}")
        if not new_text:
            raise LiteralRewriteError(
                f"--rewrite-literal: empty NEW in {spec!r}")
        old_key = _canon_literal(old_text)
        if old_key is None:
            raise LiteralRewriteError(
                f"--rewrite-literal: OLD {old_text!r} is not a FIRRTL literal "
                f"(expected e.g. 7, 0h1f, h1f, 0b101)")
        if old_key in seen:
            raise LiteralRewriteError(
                f"--rewrite-literal: OLD {old_text!r} appears in both "
                f"{seen[old_key]!r} and {spec!r}")
        seen[old_key] = spec
        typed = _TYPED_NEW_RE.match(new_text)
        if typed:
            new_key = _canon_literal(typed.group("lit"))
            if new_key is None:
                raise LiteralRewriteError(
                    f"--rewrite-literal: NEW {new_text!r} is not a valid typed "
                    f"literal value")
            width = int(typed.group("width"))
            if int(new_key[1], _RADIX[new_key[0]]) >> width:
                raise LiteralRewriteError(
                    f"--rewrite-literal: NEW {new_text!r} does not fit "
                    f"{typed.group('kind')}<{width}>")
            rule = LiteralRule(spec=spec, old_text=old_text, new_text=new_text,
                               old_key=old_key, new_key=new_key,
                               new_kind=typed.group("kind"),
                               new_width=width)
        else:
            new_key = _canon_literal(new_text)
            if new_key is None:
                raise LiteralRewriteError(
                    f"--rewrite-literal: NEW {new_text!r} is not a FIRRTL "
                    f'literal (expected e.g. 7, 0h1f, h1f, or UInt<32>("h1f"))')
            rule = LiteralRule(spec=spec, old_text=old_text, new_text=new_text,
                               old_key=old_key, new_key=new_key)
        rules.append(rule)
    return rules
