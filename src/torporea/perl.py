"""Perl (Mojolicious::Lite / Dancer2) -> RPoem server.

Reads route declarations (`get '/path' => sub { ... };`, also post/put/del/del(ete)/any) from
`.pl` / `.pm` / `.psgi` files that use Mojolicious::Lite or Dancer/Dancer2. Route placeholders
`:name` and Mojolicious `<name>` become RPoem `:name`.

A handler body is translated only when, after dropping `my $c = shift;` and any number of
`my $x = EXPR;` text assignments, its final statement is exactly one of:

* Mojolicious: `$c->render(text => EXPR)` or `$c->render(json => LITERAL)`
* Dancer:      `return EXPR` / a bare final `EXPR`, or `return to_json/encode_json(LITERAL)`

where EXPR is string literals and route parameters joined with `.`
(`$c->param('name')`, `$c->stash('name')`, `route_parameters->get('name')`, `param('name')`),
and LITERAL is a hash/array of scalars. Everything else answers 501 with a TODO. Single-quoted
strings are literal; double-quoted strings are accepted only without `$`/`@` interpolation.
Output reuses the PHP emitter (same RPoem server shape).
"""
from __future__ import annotations

import os
import re

from . import rsemit
from .php import _balanced, render_main

_ROUTE = re.compile(r"^\s*(get|post|put|del|delete|patch|any)\s*(?:\(\s*)?(?:\[([^\]]*)\]\s*(?:,|=>)\s*)?(['\"])(.*?)\3\s*(?:,|=>)\s*(?:\[((?:[^\[\]]|\[[^\]]*\])*)\]\s*(?:,|=>)\s*)?sub\s*(?:\([^)]*\)\s*)?\{", re.M)


class _Unsupported(Exception):
    pass


_TOK = re.compile(r"""\s*(?:(?P<str>'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\])*")|(?P<num>-?\d+(?:\.\d+)?)|(?P<param>\$c->(?:param|stash)\(\s*['"](\w+)['"]\s*\)|route_parameters->get\(\s*['"](\w+)['"]\s*\)|\bparam\(\s*['"](\w+)['"]\s*\)|query_parameters->get\(\s*['"](\w+)['"]\s*\)|body_parameters->get\(\s*['"](\w+)['"]\s*\)|\$c->req->json->\{\s*['"]?(\w+)['"]?\s*\})|(?P<var>\$\w+)|(?P<op>=>|[{}\[\],.()])|(?P<word>[A-Za-z_]\w*))""")


def _toks(s: str):
    out, pos = [], 0
    while s[pos:].strip():
        m = _TOK.match(s, pos)
        if not m:
            raise _Unsupported(s[pos:pos + 20])
        pos = m.end()
        k = m.lastgroup
        if k == "param" and m.group(9):
            out.append(("jparam", m.group(9)))  # $c->req->json->{k}: JSON body only
        elif k == "param":
            out.append(("param", m.group(4) or m.group(5) or m.group(6) or m.group(7) or m.group(8)))
        else:
            out.append((k, m.group(k)))
    return out


def _unquote(lit: str) -> str:
    body = lit[1:-1]
    if lit[0] == "'":
        return body.replace("\\'", "'").replace("\\\\", "\\")
    if re.search(r"(?<!\\)[$@]", body):
        raise _Unsupported("interpolation")
    return body.encode("latin-1", "backslashreplace").decode("unicode_escape").encode("latin-1").decode("utf-8")


class _P:
    def __init__(self, s, params, env=None):
        self.t, self.i, self.params = _toks(s), 0, params
        self.env = env or {}

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def take(self, v=None):
        k, val = self.peek()
        if k is None or (v is not None and val != v):
            raise _Unsupported("expected %s" % v)
        self.i += 1
        return k, val

    def literal(self):
        """Returns an rsemit value tree (constants as ("lit", x))."""
        k, v = self.peek()
        if k in ("param", "jparam", "var") or (k == "str" and self._concat_ahead()):
            parts = self.text()
            if len(parts) == 1 and parts[0][0] == "query":
                return ("qopt", parts[0][1][0])  # a missing param is undef -> JSON null
            if len(parts) == 1 and parts[0][0] == "jq":
                return ("jqopt", parts[0][1][0])
            return ("str", parts)
        if v == "{":
            self.take()
            d = []
            while self.peek()[1] != "}":
                kk, kv = self.take()
                key = _unquote(kv) if kk == "str" else kv if kk in ("word", "num") else None
                if key is None:
                    raise _Unsupported("hash key")
                self.take("=>")
                d.append((key, self.literal()))
                if self.peek()[1] == ",":
                    self.take(",")
            self.take("}")
            return ("dict", d)
        if v == "[":
            self.take()
            a = []
            while self.peek()[1] != "]":
                a.append(self.literal())
                if self.peek()[1] == ",":
                    self.take(",")
            self.take("]")
            return ("list", a)
        if k == "num":
            self.take()
            return ("lit", float(v) if "." in v else int(v))
        if k == "str":
            self.take()
            return ("lit", _unquote(v))
        if k == "word" and v == "undef":
            self.take()
            return ("lit", None)
        raise _Unsupported(str(v))

    def _concat_ahead(self):
        return self.i + 1 < len(self.t) and self.t[self.i + 1][1] == "."

    def text(self):
        parts = []
        while True:
            k, v = self.take()
            if k == "str":
                parts.append(("lit", _unquote(v)))
            elif k == "param" and v in self.params:
                parts.append(("param", v))
            elif k == "jparam":
                parts.append(("jq", (v, "")))
            elif k == "param":
                # Mojolicious param() / Dancer param()/query_parameters: not a placeholder, so the query (or form body)
                parts.append(("query", (v, "")))
            elif k == "var" and v[1:] in self.env:
                parts.extend(self.env[v[1:]])
            elif k == "word" and v == "undef":
                parts.append(("lit", ""))  # undef joins as ""
            else:
                raise _Unsupported(str(v))
            if self.peek()[1] != ".":
                return parts
            self.take(".")

    def done(self):
        return self.i == len(self.t)


def _split(b: str):
    out, cur = [], ""
    for piece in re.split(r"('(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\")", b):
        if piece[:1] in ("'", '"'):
            cur += piece
            continue
        segs = piece.split(";")
        cur += segs[0]
        for sg in segs[1:]:
            out.append(cur.strip())
            cur = sg
    if cur.strip():
        out.append(cur.strip())
    return [x for x in out if x]


NODES = {}  # (METHOD, path, file) -> response tree, for reaxt_bridge
_LAST = [None]


def _wrap(kind, val, status):
    """Old shapes for constants (kept for compatibility), rsemit raw code for dynamic values."""
    _LAST[0] = (kind, val, status, [])
    if kind == "text" and all(k == "lit" for k, _ in val):
        tr = ("text", val)
    elif kind == "text":
        # placeholders are percent-decoded by Mojolicious/Dancer; undef prints as ""
        tr = rsemit.response("text", val, 200, (), "input", "")
    elif rsemit.is_const(val):
        tr = ("json", rsemit.const(val))
    else:
        tr = rsemit.response("json", val, 200, (), "input", "")
    return tr if status == 200 else ("status", status, tr)


def _last(b: str, params: list, env: dict, status: int = 200, serializer: bool = False):
    m = re.fullmatch(r"(?:return\s+)?\$\w+->render\s*\(\s*(text|json)\s*=>\s*(.*)\)", b, re.S)
    if m:
        p = _P(m.group(2), params, env)
        val = p.text() if m.group(1) == "text" else p.literal()
        if p.peek()[1] == ",":
            p.take(",")
            k, w = p.take()
            if w != "status":
                return None  # other render options are not translated
            p.take("=>")
            k, n = p.take()
            if k != "num" or not 100 <= int(n) <= 599:
                return None
            status = int(n)
        return _wrap(m.group(1), val, status) if p.done() else None
    m = re.fullmatch(r"(?:return\s+)?(?:to_json|encode_json)\s*\(?\s*(.*?)\s*\)?", b, re.S)
    if m and re.match(r"(?:return\s+)?(?:to_json|encode_json)", b):
        p = _P(m.group(1), params, env)
        v = p.literal()
        return _wrap("json", v, status) if p.done() else None
    m = re.fullmatch(r"(?:return\s+)?(.*)", b, re.S)
    if serializer and m.group(1).lstrip()[:1] in ("{", "["):
        p = _P(m.group(1), params, env)
        v = p.literal()
        return _wrap("json", v, status) if p.done() else None
    p = _P(m.group(1), params, env)
    r = p.text()
    return _wrap("text", r, status) if p.done() else None


def translate(body: str, params: list, serializer: bool = False):
    """Zero or more `my $x = EXPR;` (text EXPR only), then one translatable final statement."""
    b = re.sub(r"(?m)#.*$", "", body)
    if serializer:
        # Dancer2 with `set serializer => 'JSON'` deserializes the body whatever its Content-Type (multipart
        # aside) and body_parameters / request->data then hold that JSON (Dancer2::Core::Request::deserialize)
        b = re.sub(r"""\bbody_parameters->get\(\s*['"](\w+)['"]\s*\)""", r"$c->req->json->{\1}", b)
        b = re.sub(r"""\brequest->data->\{\s*['"]?(\w+)['"]?\s*\}""", r"$c->req->json->{\1}", b)
    b = re.sub(r"^\s*my\s*\(?\s*\$\w+\s*\)?\s*=\s*(?:shift|@_)\s*;", "", b).strip()
    stmts = _split(b)
    if not stmts:
        return None
    env = {}
    status = 200
    try:
        for st in stmts[:-1]:
            ms = re.fullmatch(r"status\s*\(?\s*(\d{3})\s*\)?", st)
            if ms and 100 <= int(ms.group(1)) <= 599:  # Dancer `status 404;`
                status = int(ms.group(1))
                continue
            m = re.fullmatch(r"my\s+\$(\w+)\s*=\s*(.+)", st, re.S)
            if not m:
                return None
            p = _P(m.group(2), params, env)
            parts = p.text()
            if not p.done():
                return None
            env[m.group(1)] = parts
        return _last(stmts[-1], params, env, status, serializer)
    except (_Unsupported, UnicodeError, ValueError):
        return None


_UNDER = re.compile(r"^\s*under\s*(?:\(\s*)?(['\"])(.*?)\1\s*(=>\s*sub\b\s*(?:\([^)]*\)\s*)?\{)?", re.M)
_PREFIX_BLOCK = re.compile(r"^\s*prefix\s+(['\"])(.*?)\1\s*=>\s*sub\s*\{", re.M)
_PREFIX_STMT = re.compile(r"^\s*prefix\s+(?:(['\"])(.*?)\1|undef)\s*;", re.M)
_GROUP = re.compile(r"^\s*group\s*\{", re.M)


_HDR = re.compile(r"""\$\w+->req->headers->header\(\s*['"]([A-Za-z0-9-]+)['"]\s*\)""")


def _gate_cond(s, params):
    """`A eq 'lit'` / `A ne 'lit'` with A a param or request header (undef compares as "", as in Perl)."""
    m = re.fullmatch(r"(.+?)\s+(eq|ne)\s+('(?:[^'\\])*'|\"(?:[^\"\\$@])*\")", s.strip(), re.S)
    if not m:
        return None
    a, lit = m.group(1).strip(), _unquote(m.group(3))
    h = _HDR.fullmatch(a)
    if h:
        v = ("hopt", h.group(1).lower())
    else:
        p = _P(a, params, {})
        v = p.literal()
        if not p.done() or v[0] != "qopt":
            return None
    return (m.group(2), v, lit, "perl")


def _gate(body, params, route):
    """Mojolicious `under '/p' => sub ($c) { return 1 if COND; [$c->render(...);] return undef; }`.
    A true return lets the route run; otherwise the rendered response, or 404 (Mojolicious's not_found)."""
    b = re.sub(r"(?m)#.*$", "", body)
    b = re.sub(r"^\s*my\s*\(?\s*\$\w+\s*\)?\s*=\s*(?:shift|@_)\s*;", "", b).strip()
    st = _split(b)
    if st == ["return 1"]:
        return route
    if len(st) not in (2, 3):
        return None
    m = re.fullmatch(r"return\s+1\s+(if|unless)\s+(.+)", st[0], re.S)
    if not m or not re.fullmatch(r"return(?:\s+(?:undef|0|''|\"\"))?|return\s*\(\s*\)", st[-1]):
        return None
    c = _gate_cond(m.group(2), params)
    if c is None:
        return None
    if m.group(1) == "unless":
        c = ("not", c)
    if len(st) == 3:
        _LAST[0] = None
        try:
            if _last(st[1], params, {}) is None:
                return None
        except (_Unsupported, UnicodeError, ValueError):
            return None
        deny = _LAST[0]
    else:
        deny = ("text", [("lit", "Not Found")], 404, [])
    return ("if", c, route, deny)


def _scopes(t: str) -> list:
    """[(start, end, prefix, gated)] in source order.

    Mojolicious::Lite: `under '/p';` applies to the rest of the enclosing `group { ... }` (or the file);
    `under '/p' => sub {...}` is a gate, so routes behind it are marked gated. Dancer: `prefix '/p' => sub { ... };`
    applies inside the block, `prefix '/p';` until the next `prefix` statement (`prefix undef;` resets)."""
    groups = []
    for g in _GROUP.finditer(t):
        e = _balanced(t, g.end() - 1)
        groups.append((g.start(), e or len(t)))

    def enclosing(pos):
        inner = [g for g in groups if g[0] < pos < g[1]]
        return min(inner, key=lambda g: g[1] - g[0]) if inner else (0, len(t))

    out = []
    for u in _UNDER.finditer(t):
        g = enclosing(u.start())
        gate = False
        if u.group(3):
            e = _balanced(t, u.end() - 1)
            gate = t[u.end():e - 1] if e else True
        out.append((u.start(), g[1], u.group(2), gate))
    for b in _PREFIX_BLOCK.finditer(t):
        e = _balanced(t, b.end() - 1)
        out.append((b.start(), e or len(t), b.group(2), False))
    stmts = list(_PREFIX_STMT.finditer(t))
    for i, s in enumerate(stmts):
        end = stmts[i + 1].start() if i + 1 < len(stmts) else len(t)
        if s.group(2):
            out.append((s.start(), end, s.group(2), False))
    return sorted(out)


def _prefix_at(scopes, pos):
    """Nested prefixes join outer to inner; within one level the latest `under` wins (Mojolicious semantics)."""
    act = [s for s in scopes if s[0] < pos < s[1]]
    pre, gated, last_end, prev, prev_gate = "", [], None, "", False
    for s in act:
        if last_end is not None and s[1] == last_end:
            # a later `under` at the same level replaces the earlier one (its prefix and its gate)
            pre = pre[: len(pre) - len(prev)]
            if prev_gate and gated is not True:
                gated = gated[:-1]
        pre += s[2].rstrip("/")
        if s[3] is True:
            gated = True  # an unterminated gate body: not translated
        elif s[3] and gated is not True:
            gated = gated + [s[3]]  # nested gates run outer to inner
        prev, last_end, prev_gate = s[2].rstrip("/"), s[1], bool(s[3])
    return pre, gated


_STASH_SET = re.compile(r"\$\w+->stash\(\s*(.*)\)", re.S)


def _gate_stash(gates, params):
    """Leading `$c->stash(k => V, ...);` statements of each gate, V a string/number literal or `$c->param('q')`.
    Returns (gates without them, {k: perl source of V}) — inner gates override outer ones — or None when a
    stash statement has another shape or its key is also a route placeholder (the capture would win)."""
    out, stash = [], {}
    for g in gates:
        b = re.sub(r"(?m)#.*$", "", g)
        b = re.sub(r"^\s*my\s*\(?\s*\$\w+\s*\)?\s*=\s*(?:shift|@_)\s*;", "", b).strip()
        st = _split(b)
        i = 0
        while i < len(st) and re.match(r"\$\w+->stash\(", st[i]):
            m = _STASH_SET.fullmatch(st[i].strip())
            if not m:
                return None
            pairs = re.findall(r"""\s*(\w+|'\w+'|"\w+")\s*=>\s*('(?:[^'\\])*'|"(?:[^"\\$@])*"|-?\d+|\$\w+->param\(\s*['"]\w+['"]\s*\))\s*(?:,|$)""", m.group(1))
            rebuilt = ",".join("%s=>%s" % pr for pr in pairs)
            if not pairs or re.sub(r"\s", "", rebuilt) != re.sub(r"\s", "", m.group(1)).rstrip(","):
                return None
            for k, v in pairs:
                k = k.strip("'\"")
                if k in params:
                    return None
                stash[k] = v
            i += 1
        if i == 0:
            out.append(g)
            continue
        out.append(";\n".join(st[i:]) + ";")
    return out, stash


def _use_stash(body, stash):
    """`$c->stash('k')` in the route reads what the gate stored."""
    for k, v in stash.items():
        body = re.sub(r"""\$\w+->stash\(\s*['"]%s['"]\s*\)""" % re.escape(k), lambda _m, v=v: v, body)
    return body


def _has_jq(x):
    if isinstance(x, (tuple, list)):
        if len(x) == 2 and x[0] in ("jq", "jqopt"):
            return True
        return any(_has_jq(y) for y in x)
    return False


def _no_jq(x):
    """The tree with every JSON-body value replaced by undef (null in JSON, "" in text)."""
    if isinstance(x, (tuple, list)):
        if len(x) == 2 and x[0] == "jqopt":
            return ("lit", None)
        if len(x) == 2 and x[0] == "jq":
            return ("lit", x[1][1] or "")
        return type(x)(_no_jq(y) for y in x)
    return x


def _join(prefix, path):
    if not prefix:
        return path
    return prefix + ("" if path == "/" else path) if path.startswith("/") else prefix + "/" + path


_QR_ROUTE = re.compile(r"^\s*(?:(?:get|post|put|del|delete|patch|any)\s*(?:\(\s*)?qr\s*[{/(!#|\[][^\n]*)", re.M)
_QR_FULL = re.compile(r"^\s*(get|post|put|del|delete|patch|any)\s*(?:\(\s*)?qr\s*\{([^}\n]*)\}([a-z]*)\s*(?:,|=>)\s*sub\b[^{]*\{", re.M)
_QR_SEG = {r"(\d+)": "digits", r"(\w+)": "word", r"([^/]+)": "any"}
# Perl matches route regexes against the decoded path (Dancer2 Request::path, Mojo::Path::to_route) with Unicode
# rules: \d is \p{Nd}, so a capture is checked per character on the percent-decoded value.
_QR_CHECK = {"digits": "_nd(c)", "word": "_w(c)", "any": "c != '/'", "rest": "c != '\\n'"}
# with the /a modifier \d and \w are ASCII only
_QR_CHECK_A = {"digits": "c.is_ascii_digit()", "word": "(c.is_ascii_alphanumeric() || c == '_')", "any": "c != '/'", "rest": "c != '\\n'"}


def _nd_ranges(test=None):
    import unicodedata
    test = test or (lambda c, cat: cat == "Nd")
    r, s, e = [], None, None
    for c in range(0x110000):
        if test(c, unicodedata.category(chr(c))):
            if s is not None and c == e + 1:
                e = c
            else:
                if s is not None:
                    r.append((s, e))
                s = e = c
    r.append((s, e))
    return r


# \p{Nd} (decimal digits) as ranges from Python's unicodedata; Rust std has no Nd-only test
ND_FN = ("fn _nd(c: char) -> bool { const R: &[(u32, u32)] = &[%s]; let x = c as u32; R.iter().any(|&(a, b)| a <= x && x <= b) }"
         % ", ".join("(0x%X, 0x%X)" % x for x in _nd_ranges()))


# Perl \w is \p{Word}: Alphabetic + Mark + Decimal_Number + Connector_Punctuation + Join_Control.
# Alphabetic = letters (L*), letter numbers (Nl) and Other_Alphabetic; the Other_Alphabetic characters outside
# marks and letters are the circled / squared / negative-squared Latin letters (So).
_OALPHA_SO = [(0x24B6, 0x24E9), (0x1F130, 0x1F149), (0x1F150, 0x1F169), (0x1F170, 0x1F189)]


def _is_word(c, cat):
    return (cat[0] in "LM" or cat in ("Nd", "Nl", "Pc") or c in (0x200C, 0x200D)
            or any(a <= c <= b for a, b in _OALPHA_SO))


W_FN = ("fn _w(c: char) -> bool { const R: &[(u32, u32)] = &[%s]; let x = c as u32; R.binary_search_by(|&(a, b)| if b < x { std::cmp::Ordering::Less } else if a > x { std::cmp::Ordering::Greater } else { std::cmp::Ordering::Equal }).is_ok() }"
        % ", ".join("(0x%X, 0x%X)" % x for x in _nd_ranges(_is_word)))

# Dancer2 Request::path / Mojo::Path: the percent-decoded path as UTF-8 characters; bytes that are not valid
# UTF-8 are kept as they are (one character per byte, as Perl's byte strings), flagged by `ok == false`.
PDEC_FN = """fn _pdec(s: &str) -> (String, bool) {
    let b = s.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'%' && i + 3 <= b.len() {
            if let Some(v) = std::str::from_utf8(&b[i + 1..i + 3]).ok().and_then(|h| u8::from_str_radix(h, 16).ok()) { out.push(v); i += 3; continue; }
        }
        out.push(b[i]);
        i += 1;
    }
    match String::from_utf8(out) { Ok(t) => (t, true), Err(e) => (e.into_bytes().iter().map(|&x| x as char).collect(), false) }
}"""

# the /i modifier on literal text: compare character by character with simple case folding
ISTARTS_FN = """fn _istarts(s: &str, lit: &str) -> Option<usize> {
    let mut n = 0;
    let mut it = s.chars();
    for l in lit.chars() {
        let c = it.next()?;
        if !(c == l || c.to_lowercase().eq(l.to_lowercase()) || c.to_uppercase().eq(l.to_uppercase())) { return None; }
        n += c.len_utf8();
    }
    Some(n)
}"""

_NF = "return hyper_compat::text_response(StatusCode::NOT_FOUND, \"text/plain; charset=utf-8\", \"Not Found\");"


def pred(kind, ascii=False, flavor="dancer"):
    """Rust test on `c` (and `ok`, the path was valid UTF-8). Dancer2 runs without `unicode_strings`, so on
    a byte string (invalid UTF-8) \\d and \\w match ASCII only; Mojolicious enables it (Mojo::Base -strict)."""
    t = (_QR_CHECK_A if ascii else _QR_CHECK)[kind]
    if flavor == "dancer" and not ascii and kind in ("digits", "word"):
        return "((ok || c.is_ascii()) && %s)" % t
    return t


def check_code(name, kind, ascii=False, flavor="dancer"):
    """RPoem: 404 unless the decoded capture is non-empty and every character is in the class. The checked value
    replaces the parameter ('%' re-escaped: the handler decodes it again), so invalid UTF-8 stays as bytes."""
    return ("if !{ let (v, ok) = _pdec(params.get(\"%s\").unwrap_or(\"\")); let _ = ok; let good = !v.is_empty() && v.chars().all(|c| %s); "
            "if good { params.0.insert(\"%s\".to_string(), v.replace('%%', \"%%25\")); } good } { %s }"
            % (name, pred(kind, ascii, flavor), name, _NF))


def _qr_route(t, start, rel, ser, out):
    """Dancer2 `get qr{^/re/(\\d+)$} => sub { my ($n) = splat; ... }`. Only anchored patterns whose
    segments are literals or one whole capture `(\\d+)` / `(\\w+)` / `([^/]+)` are served; a capture that does
    not match its class answers 404 (Dancer tries no other route and answers 404). Returns True when served."""
    m = _QR_FULL.match(t, start)
    if not m or not re.search(r"^\s*use\s+Dancer2?\b", t, re.M):
        return False
    rx, flags = m.group(2), m.group(3)
    # modifiers: /a (ASCII \d \w), /u (Unicode, the default here), /i (literals ignore case), /x (no-op when the
    # pattern has no whitespace or comments); anything else (/s /m ...) is not translated
    if set(flags) - set("aiux") or ("x" in flags and re.search(r"[\s#]", rx)):
        return False
    ascii, icase = "a" in flags, "i" in flags
    if not (rx.startswith("^/") and rx.endswith("$")):
        return False  # unanchored patterns match substrings; not reproducible with fixed paths
    items, caps, kinds, mixed = [], [], [], set()
    sl = rx[2:-1].replace("\\/", "/").split("/")
    for idx, sg in enumerate(sl):
        if sg in _QR_SEG:
            caps.append("_s%d" % (len(caps) + 1))
            kinds.append(_QR_SEG[sg])
            items.append(("cap", caps[-1]))
        elif sg == "(.+)" and idx == len(sl) - 1:
            # (.+) at the end may span several segments: the router's catch-all `*name`
            caps.append("_s%d" % (len(caps) + 1))
            kinds.append("rest")
            items.append(("rest", caps[-1]))
        elif re.fullmatch(r"(?:[A-Za-z0-9_-]|\\\.)+", sg):
            if icase and re.search(r"[A-Za-z]", sg):
                # a case-insensitive literal segment cannot be a router literal: matched in the handler
                items.append(("mixed", "_g%d" % (idx + 1), [["ilit", sg.replace("\\.", ".")]]))
            else:
                items.append(("lit", sg.replace("\\.", ".")))
        else:
            # several captures in one segment, e.g. (\d+)-(\d+): parsed in the handler
            toks = []
            for tm in re.finditer(r"\((\\d\+|\\w\+|\[\^/\]\+)\)|(\\\.|[A-Za-z0-9_-])", sg):
                if tm.group(1):
                    toks.append(["cap", _QR_SEG["(" + tm.group(1) + ")"]])
                else:
                    ch = tm.group(2).replace("\\.", ".")
                    if toks and toks[-1][0] in ("lit", "ilit"):
                        toks[-1][1] += ch
                    else:
                        toks.append(["ilit" if icase else "lit", ch])
            if "".join(x.group(0) for x in re.finditer(r"\((\\d\+|\\w\+|\[\^/\]\+)\)|(\\\.|[A-Za-z0-9_-])", sg)) != sg:
                return False
            if not any(x[0] == "cap" for x in toks):
                return False
            for i, x in enumerate(toks):
                if x[0] != "cap":
                    continue
                if i + 1 < len(toks) and toks[i + 1][0] == "cap":  # (lit and ilit both end a capture)
                    return False  # two captures in a row: ambiguous split
                if x[1] == "any" and i != len(toks) - 1:
                    return False  # [^/]+ only as the last piece (greedy)
                if i + 1 < len(toks):
                    c0 = toks[i + 1][1][0]
                    if (x[1] == "digits" and c0.isdigit()) or (x[1] == "word" and (c0.isalnum() or c0 == "_")):
                        return False  # the literal after a capture must end it
            for x in toks:
                if x[0] == "cap":
                    caps.append("_s%d" % (len(caps) + 1))
                    kinds.append(x[1])
                    mixed.add(caps[-1])
                    x.append(caps[-1])
            items.append(("mixed", "_g%d" % (idx + 1), toks))

    def _path(ren):
        out = []
        for it in items:
            if it[0] == "lit":
                out.append(it[1])
            elif it[0] == "cap":
                out.append(":" + ren.get(it[1], it[1]))
            elif it[0] == "rest":
                out.append("*" + ren.get(it[1], it[1]))
            else:
                out.append(":" + it[1])
        return "/" + "/".join(out)
    path = _path({})
    e = _balanced(t, m.end() - 1)
    if not e:
        return False
    body = t[m.end():e - 1]
    sm = re.search(r"\bmy\s*\(([^)]*)\)\s*=\s*splat\s*;", body)
    if re.search(r"\bsplat\b", body) and not sm:
        return False
    if sm:
        names = [x.strip() for x in sm.group(1).split(",") if x.strip()]
        if len(names) > len(caps) or any(not re.fullmatch(r"\$\w+", x) for x in names):
            return False
        body = body[:sm.start()] + body[sm.end():]
        # name each capture after its splat variable when that is a fresh, unique name
        ren = {}
        for i, nm in enumerate(names):
            v = nm[1:]
            if v not in ren.values() and v not in caps and re.fullmatch(r"[a-z]\w*", v):
                ren[caps[i]] = v
        caps = [ren.get(c, c) for c in caps]
        mixed = {ren.get(c, c) for c in mixed}
        for it in items:
            if it[0] == "mixed":
                for x in it[2]:
                    if x[0] == "cap":
                        x[2] = ren.get(x[2], x[2])
        path = _path(ren)
        for nm, cp in zip(names, caps):
            body = re.sub(re.escape(nm) + r"\b(?!\s*=)", "route_parameters->get('%s')" % cp, body)
    meth = {"del": "DELETE", "delete": "DELETE", "any": "ANY"}.get(m.group(1), m.group(1).upper())
    _LAST[0] = None
    tr = translate(body, caps, ser)
    node = _LAST[0] if tr is not None else None
    checks = " ".join(check_code(c, k, ascii) for c, k in zip(caps, kinds) if c not in mixed)
    nf = _NF
    split = []
    for it in items:
        if it[0] != "mixed":
            continue
        # decode the segment, read it left to right; store each piece with '%' re-escaped (the handler decodes again)
        code = ["let (seg, ok) = _pdec(params.get(\"%s\").unwrap_or(\"\")); let _ = ok; let mut rest = seg.as_str();" % it[1]]
        for x in it[2]:
            if x[0] == "lit":
                code.append("if !rest.starts_with(%s) { %s } rest = &rest[%d..];" % (rsemit.rs(x[1]), nf, len(x[1].encode())))
            elif x[0] == "ilit":
                code.append("match _istarts(rest, %s) { Some(n) => rest = &rest[n..], None => { %s } }" % (rsemit.rs(x[1]), nf))
            elif x[1] == "any":
                code.append("if rest.is_empty() || rest.contains('/') { %s } params.0.insert(\"%s\".to_string(), rest.replace('%%', \"%%25\")); rest = \"\";" % (nf, x[2]))
            else:
                code.append("let n: usize = rest.chars().take_while(|&c| %s).map(|c| c.len_utf8()).sum(); if n == 0 { %s } params.0.insert(\"%s\".to_string(), rest[..n].replace('%%', \"%%25\")); rest = &rest[n..];"
                            % (pred(x[1], ascii), nf, x[2]))
        code.append("if !rest.is_empty() { %s }" % nf)
        split.append("{ " + " ".join(code) + " }")
    if split or checks:
        checks = "let mut params = params; " + " ".join(split) + " " + checks
    for mm in (["GET", "POST", "PUT", "DELETE"] if meth == "ANY" else [meth]):
        n, t2 = node, tr
        if n is not None and ser and mm in ("POST", "PUT", "PATCH", "DELETE"):
            n = ("dguard", n)
            t2 = rsemit.response("tree", n, 200, (), "input", "")
        if t2 is not None and checks:
            t2 = ("raw", checks + " " + t2[1], t2[2])
        if n is not None:
            NODES[(mm, path, rel)] = n
            # Reaxt: one String input per capture (a split segment's pieces too), each checked for its class
            # (inputs are characters already: no byte guard)
            CHECKS[(mm, path, rel)] = [(c, (_QR_CHECK_A if ascii else _QR_CHECK)[k]) for c, k in zip(caps, kinds)]
            if any(it[0] == "mixed" for it in items):
                FIELDS[(mm, path, rel)] = list(caps)
        out.append((mm, path, caps, t2, rel))
        if any(it[0] == "mixed" and any(x[0] == "ilit" for x in it[2]) for it in items):
            LATE.add((mm, path, rel))
    return True


LATE = set()  # routes whose literal segments became placeholders (/i): registered last, the router takes the first match
FIELDS = {}  # (METHOD, path, file) -> Reaxt input names when they differ from the path placeholders
def _restrictions(src, params, t):
    """Mojolicious `get '/n/:id' => [id => qr/\\d+/] => sub ...`: the placeholder must match the restriction
    (anchored, on the decoded path, Unicode rules); otherwise the route does not match -> 404.
    Supported: qr/\\d+/, qr/\\w+/, qr/[^\\/]+/ and a list of literals. Returns [(name, char test, RPoem code)] or None."""
    if not re.search(r"^\s*use\s+Mojolicious::Lite\b", t, re.M):
        return None
    out = []
    for mm in re.finditer(r"(\w+)\s*=>\s*(qr\s*([/{!|#])(.*?)(?:/|\}|!|\||#)\w*|\[[^\]]*\]|qw\s*[(\[{/][^)\]}/]*[)\]}/])", src):
        name, v = mm.group(1), mm.group(2)
        if name not in params:
            return None
        if v.startswith("qr"):
            rx = mm.group(4)
            kind = {r"\d+": "digits", r"\w+": "word", r"[^/]+": "any", r"[^\/]+": "any"}.get(rx)
            fm = re.search(r"[/}!|#]([a-z]*)$", v)
            flags = fm.group(1) if fm else "?"
            if kind is None or set(flags) - set("aiux"):  # /i does not change \d \w [^/]; /x is a no-op here
                return None
            a = "a" in flags
            out.append((name, (_QR_CHECK_A if a else _QR_CHECK)[kind], check_code(name, kind, a, "mojo")))
        else:
            words = re.findall(r"'([^']*)'|\"([^\"$@]*)\"|(\w[\w.-]*)", re.sub(r"^qw\s*.|^\[|.$", "", v) if v.startswith("qw") else v[1:-1])
            lits = [a or b or c for a, b, c in words]
            if not lits:
                return None
            test = "matches!(v.as_str(), %s)" % " | ".join(rsemit.rs(x) for x in lits)
            code = ("if !{ let (v, _) = _pdec(params.get(\"%s\").unwrap_or(\"\")); %s } { %s }" % (name, test, _NF))
            out.append((name, "LIT:" + test, code))
    if len(out) != len(re.findall(r"=>", src)):
        return None
    return out


CHECKS = {}  # (METHOD, path, file) -> [(capture, char test)] for Reaxt actions of regex routes
MISSING = []  # routes found but not served (no fixed path), for MIGRATION.md


def routes(root: str) -> list:
    MISSING.clear()
    CHECKS.clear()
    FIELDS.clear()
    LATE.clear()
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in ("local", "blib", ".git", "node_modules")]
        for fn in sorted(files):
            if not fn.endswith((".pl", ".pm", ".psgi")):
                continue
            p = os.path.join(d, fn)
            t = open(p, encoding="utf-8", errors="replace").read()
            if not re.search(r"^\s*use\s+(Mojolicious::Lite|Dancer2?)\b", t, re.M):
                continue
            t = re.sub(r"(?ms)^=\w+.*?^=cut\s*$", "", t)  # POD
            rel = os.path.relpath(p, root).replace("\\", "/")
            ser = bool(re.search(r"^\s*set\s+serializer\s*=>\s*['\"]JSON['\"]", t, re.M))
            scopes = _scopes(t)
            for q in _QR_ROUTE.finditer(t):
                # Dancer regex routes: a simple anchored qr{^/a/(\d+)$} becomes a fixed path with placeholders
                # (served, captures via `my (..) = splat;`); anything else has no fixed path: listed, not served
                if _qr_route(t, q.start(), rel, ser, out):
                    continue
                MISSING.append("`%s` (%s, line %d): %s; not served by the converted server"
                               % (re.sub(r"\s+", " ", q.group(0).strip())[:80], rel, t.count("\n", 0, q.start()) + 1,
                                  "regex route"))
            for m in _ROUTE.finditer(t):
                meth = {"del": "DELETE", "any": "ANY"}.get(m.group(1), m.group(1).upper())
                if m.group(2) is not None:  # any ['get', 'post'] => '/p' (Mojolicious: any [qw(GET POST)] => '/p')
                    ms = re.findall(r"\w+", re.sub(r"\bqw\b", "", m.group(2)))
                    ms = [{"del": "DELETE"}.get(x.lower(), x.upper()) for x in ms]
                    if m.group(1) != "any" or not ms or any(x not in ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS") for x in ms):
                        continue
                    meth = ms
                pre, gated = _prefix_at(scopes, m.start())
                path = re.sub(r"<(\w+)>", r":\1", _join(pre, m.group(4)))
                path = re.sub(r"[:*](\w+)", r":\1", path)
                params = re.findall(r":(\w+)", path)
                rchecks = []
                if m.group(5) is not None:
                    rchecks = _restrictions(m.group(5), params, t)
                    if rchecks is None:
                        MISSING.append("`%s` (%s, line %d): placeholder restriction not translated; not served by the converted server"
                                       % (re.sub(r"\s+", " ", m.group(0).strip())[:80], rel, t.count("\n", 0, m.start()) + 1))
                        continue
                e = _balanced(t, m.end() - 1)
                _LAST[0] = None
                body = t[m.end():e - 1] if e else ""
                if isinstance(gated, list) and gated:
                    sv = _gate_stash(gated, params)
                    if sv is None:
                        gated = True
                    else:
                        gated, stash = sv
                        body = _use_stash(body, stash)
                # Mojolicious: a stash key that is neither a placeholder nor set by a gate is undef
                body = re.sub(r"""\$\w+->stash\(\s*['"](\w+)['"]\s*\)""",
                              lambda mm: mm.group(0) if mm.group(1) in params else "undef", body)
                # an `under` with a callback is a gate (auth etc.); routes behind it are not translated
                tr = translate(body, params, ser) if e and gated is not True else None
                node = _LAST[0] if tr is not None else None
                if tr is not None and isinstance(gated, list) and gated:
                    for g in reversed(gated):  # the outer gate runs first, so it wraps the inner ones
                        node = _gate(g, params, node) if node is not None else None
                    tr = rsemit.response("tree", node, 200, (), "input", "") if node is not None else None
                for mm in (["GET", "POST", "PUT", "DELETE"] if meth == "ANY" else meth if isinstance(meth, list) else [meth]):
                    if mm in ("HEAD", "OPTIONS"):
                        continue
                    n, t2 = node, tr
                    if n is not None and ser and mm == "GET" and _has_jq(n):
                        # Dancer2 does not deserialize a GET body: request->data / body values are undef
                        n = _no_jq(n)
                        t2 = rsemit.response("tree", n, 200, (), "input", "")
                    if n is not None and ser and mm in ("POST", "PUT", "PATCH", "DELETE"):
                        # Dancer2 deserializes the body only for these methods (also under `any`): invalid JSON -> 500
                        n = ("dguard", n)
                        t2 = rsemit.response("tree", n, 200, (), "input", "")
                    if t2 is not None and rchecks:
                        t2 = ("raw", "let mut params = params; " + " ".join(code for _, _, code in rchecks) + " " + t2[1], t2[2])
                    if n is not None:
                        NODES[(mm, path, rel)] = n
                        if rchecks:
                            CHECKS[(mm, path, rel)] = [(c, rc) for c, rc, _ in rchecks]
                    out.append((mm, path, params, t2, rel))
    out.sort(key=lambda r: (r[0], r[1], r[4]) in LATE)  # stable: keeps the source order otherwise
    return out


def write(root: str, out: str, rpoem_path: str = "F:/RPoem") -> dict:
    rts = routes(root)
    rp = os.path.abspath(rpoem_path).replace("\\", "/")
    os.makedirs(os.path.join(out, "src"), exist_ok=True)
    with open(os.path.join(out, "Cargo.toml"), "w", encoding="utf-8", newline="\n") as f:
        f.write('[package]\nname = "perl-ported"\nversion = "0.1.0"\nedition = "2021"\n\n[dependencies]\n'
                'open-runo-poem-compat = { path = "%s/crates/open-runo-poem-compat" }\n'
                'open-runo-poem-compat-macro = { path = "%s/crates/open-runo-poem-compat-macro" }\n'
                'getrandom = "0.2"\nhttp-body-util = "0.1"\nserde_json = "1"\ntokio = { version = "1", features = ["rt-multi-thread", "macros", "net"] }\n' % (rp, rp))
    main = render_main(rts, laravel=False).replace("PHP(Laravel)", "Perl(Mojolicious/Dancer)").replace("(Laravel)", "(Perl)").replace("unwrap_or(3002)", "unwrap_or(3003)")
    for key, fn in (("_nd(c)", ND_FN), ("_w(c)", W_FN), ("_pdec(", PDEC_FN), ("_istarts(", ISTARTS_FN)):
        if key in main:
            main += "\n" + fn + "\n"
    with open(os.path.join(out, "src", "main.rs"), "w", encoding="utf-8", newline="\n") as f:
        f.write(main)
    done = sum(1 for r in rts if r[3] is not None)
    return {"routes": len(rts), "translated": done, "todo": len(rts) - done,
            "patch": sum(1 for r in rts if r[0] == "PATCH"),
            "untranslated": [(r[0], r[1], r[4], "") for r in rts if r[3] is None], "missing": list(MISSING)}
