"""PHP (Laravel) -> RPoem server.

Reads `routes/web.php` and `routes/api.php` (api routes get the `/api` prefix), resolves each
handler (closure, `fn() =>`, `[XController::class, 'm']`, `'XController@m'`) and translates the
handler only when its body is zero or more simple local assignments (`$x = EXPR;`) followed by
one return of something we can translate exactly:

* a string literal, or a concatenation of string literals and route parameters (`'Hi ' . $name`)
* a PHP array literal of scalars / nested arrays, returned as is or via `response()->json([...])`

Everything else becomes HTTP 501 with a TODO naming the original route and file. Business logic
is never claimed as ported. The output keeps the original URLs (it is a migration of an existing
app), served by RPoem's poem-compatible API.
"""
from __future__ import annotations

import json
import os
import re

_ROUTE = re.compile(r"Route::(get|post|put|patch|delete|any)\s*\(\s*(['\"])(.*?)\2\s*,", re.S)
_CTRL_ARR = re.compile(r"\[\s*\\?([\w\\]+)::class\s*,\s*['\"](\w+)['\"]\s*\]")
_CTRL_STR = re.compile(r"['\"]([\w\\]+)@(\w+)['\"]")


def _balanced(text: str, i: int, open_ch: str = "{", close_ch: str = "}"):
    """Index just after the bracket that closes text[i] (which must be open_ch); skips strings."""
    depth, q = 0, None
    while i < len(text):
        c = text[i]
        if q:
            if c == "\\":
                i += 2
                continue
            if c == q:
                q = None
        elif c in "'\"":
            q = c
        elif c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


def _strip_comments(t: str) -> str:
    t = re.sub(r"/\*.*?\*/", "", t, flags=re.S)
    return re.sub(r"(?m)^\s*(//|#).*$", "", t)


def _handler_body(text: str, start: int):
    """Returns ('body', php-statements) / ('ctrl', (class, method)) / (None, None) for the handler after start."""
    rest = text[start:]
    m = re.match(r"\s*(?:static\s+)?function\s*\([^)]*\)\s*(?:use\s*\([^)]*\)\s*)?(?::\s*[\w\\?]+\s*)?\{", rest)
    if m:
        b = start + m.end() - 1
        e = _balanced(text, b)
        return ("body", text[b + 1:e - 1]) if e else (None, None)
    m = re.match(r"\s*fn\s*\([^)]*\)\s*(?::\s*[\w\\?]+\s*)?=>", rest)
    if m:
        expr_start = start + m.end()
        depth, i = 0, expr_start
        while i < len(text):
            c = text[i]
            if c in "([{":
                depth += 1
            elif c in ")]}":
                if depth == 0:
                    break
                depth -= 1
            i += 1
        return "body", "return " + text[expr_start:i].strip() + ";"
    m = _CTRL_ARR.match(rest.lstrip()) or _CTRL_STR.match(rest.lstrip())
    if m:
        return "ctrl", (m.group(1).split("\\")[-1], m.group(2))
    return None, None


def _controller_method(root: str, cls: str, meth: str):
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in ("vendor", "node_modules", ".git", "storage")]
        if cls + ".php" in files:
            p = os.path.join(d, cls + ".php")
            t = _strip_comments(open(p, encoding="utf-8", errors="replace").read())
            m = re.search(r"function\s+%s\s*\([^)]*\)\s*(?::\s*[\w\\?]+\s*)?\{" % re.escape(meth), t)
            if m:
                e = _balanced(t, m.end() - 1)
                return (t[m.end():e - 1] if e else None), os.path.relpath(p, root)
            return None, os.path.relpath(p, root)
    return None, None


# --- PHP literal parsing -------------------------------------------------------------------

class _Unsupported(Exception):
    pass


def _tokens(s: str):
    pos = 0
    tok = re.compile(r"""\s*(?:(?P<str>'(?:\\.|[^'\\])*'|"(?:\\.|[^"\\$])*")|(?P<num>-?\d+(?:\.\d+)?)|(?P<var>\$\w+)|(?P<op>=>|->|[\[\],.();])|(?P<word>[A-Za-z_]\w*))""")
    while pos < len(s):
        if not s[pos:].strip():
            break
        m = tok.match(s, pos)
        if not m:
            raise _Unsupported(s[pos:pos + 20])
        pos = m.end()
        kind = m.lastgroup
        yield kind, m.group(kind)


def _unquote(lit: str) -> str:
    body = lit[1:-1]
    if lit[0] == "'":
        return body.replace("\\'", "'").replace("\\\\", "\\")
    return bytes(body, "utf-8").decode("unicode_escape").encode("latin-1").decode("utf-8")


class _P:
    def __init__(self, s, params, env=None):
        self.t = list(_tokens(s))
        self.i = 0
        self.params = params
        self.env = env or {}

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else (None, None)

    def take(self, val=None):
        k, v = self.peek()
        if val is not None and v != val:
            raise _Unsupported("expected %s got %s" % (val, v))
        self.i += 1
        return k, v

    def value(self):
        k, v = self.peek()
        if k == "var" and self.env.get(v[1:], ("", None))[0] == "json":
            self.take()
            return self.env[v[1:]]
        if k == "var" and v == "$request" and self.t[self.i + 1:self.i + 5] == [("op", "->"), ("word", "all"), ("op", "("), ("op", ")")]:
            self.i += 5
            return ("input_all",)
        if k == "var" and v == "$request" and self.t[self.i + 1:self.i + 3] and self.t[self.i + 1] == ("op", "->") and self.t[self.i + 2] in (("word", "only"), ("word", "except")):
            mode = self.t[self.i + 2][1]
            self.i += 3
            self.take("(")
            arr = self.value()
            self.take(")")
            if arr[0] != "json" or not isinstance(arr[1], list) or not all(isinstance(x, str) for x in arr[1]):
                raise _Unsupported("$request->%s needs a list of literal keys" % mode)
            return ("input_all", mode, list(arr[1]))
        if v == "[":
            return ("json", self.array())
        if k == "word" and v.lower() in ("true", "false", "null"):
            self.take()
            return ("json", {"true": True, "false": False, "null": None}[v.lower()])
        if k == "num":
            self.take()
            return ("json", float(v) if "." in v else int(v))
        if k == "word" and v == "response":
            r = self._response()
            hs = []
            while self.peek()[1] == "->" and self.t[self.i + 1] == ("word", "header"):
                self.take("->"); self.take(); self.take("(")
                hk = self.value(); self.take(","); hv = self.value(); self.take(")")
                if any(x[0] != "text" or any(p[0] != "lit" for p in x[1]) for x in (hk, hv)):
                    raise _Unsupported("non-literal header")
                hs.append(("".join(p[1] for p in hk[1]), "".join(p[1] for p in hv[1])))
            return ("hdr", hs, r) if hs else r
        return self.concat()

    def _response(self):
        self.take(); self.take("(")
        if self.peek()[1] != ")":
            body = self.value()
            code = 200
            if self.peek()[1] == ",":
                self.take(",")
                kc, vc = self.take()
                if kc != "num":
                    raise _Unsupported("non-literal status")
                code = int(vc)
            self.take(")")
            if body[0] not in ("text", "json") or (body[0] == "json" and not isinstance(body[1], str)):
                raise _Unsupported("response() body")
            if body[0] == "json":
                body = ("text", [("lit", body[1])])
            return ("status", code, body) if code != 200 else body
        self.take(")")
        self.take("->"); k2, v2 = self.take()
        if v2 != "json":
            raise _Unsupported("response()->" + v2)
        self.take("(")
        inner = self.value()
        code = 200
        if self.peek()[1] == ",":
            self.take(",")
            kc, vc = self.take()
            if kc != "num":
                raise _Unsupported("non-literal status")
            code = int(vc)
        self.take(")")
        if code != 200:
            if inner[0] not in ("json", "input_all"):
                raise _Unsupported("json of non-literal")
            return ("status", code, inner)
        if inner[0] == "input_all":
            return inner
        if inner[0] != "json":
            raise _Unsupported("json of non-literal")
        return ("json", inner[1])

    def concat(self):
        parts = []
        while True:
            k, v = self.take()
            if k == "str":
                parts.append(("lit", _unquote(v)))
            elif k == "var" and v[1:] in self.env and self.env[v[1:]][0] == "text":
                parts.extend(self.env[v[1:]][1])
            elif k == "var" and v[1:] in self.params:
                parts.append(("param", v[1:]))
            elif (k == "var" and v == "$request" and self.peek()[1] == "->") or (k == "word" and v == "request" and self.peek()[1] == "("):
                # $request->input('x'[, 'def']) / ->query / ->get / request('x'[, 'def']) -> query-string value
                if v == "$request":
                    self.take("->")
                    _, meth = self.take()
                    if meth not in ("input", "query", "get"):
                        raise _Unsupported("$request->" + str(meth))
                self.take("(")
                k2, name = self.take()
                if k2 != "str":
                    raise _Unsupported("request key")
                default = ""
                if self.peek()[1] == ",":
                    self.take(",")
                    k3, d = self.take()
                    if k3 == "str":
                        default = _unquote(d)
                    elif k3 == "num":
                        default = d
                    else:
                        raise _Unsupported("request default")
                self.take(")")
                parts.append(("query", (_unquote(name), default)))
            else:
                raise _Unsupported(str(v))
            if self.peek()[1] != ".":
                break
            self.take(".")
        return ("text", parts)

    def array(self):
        self.take("[")
        items, keyed = [], None
        while self.peek()[1] != "]":
            v = self.value()
            if v[0] != "json" and not (v[0] == "text" and all(p[0] == "lit" for p in v[1])):
                raise _Unsupported("non-literal in array")
            val = v[1] if v[0] == "json" else "".join(p[1] for p in v[1])
            if self.peek()[1] == "=>":
                self.take("=>")
                v2 = self.value()
                if v2[0] != "json" and not (v2[0] == "text" and all(p[0] == "lit" for p in v2[1])):
                    raise _Unsupported("non-literal value")
                val2 = v2[1] if v2[0] == "json" else "".join(p[1] for p in v2[1])
                if keyed is False:
                    raise _Unsupported("mixed array")
                keyed = True
                items.append((str(val), val2))
            else:
                if keyed:
                    raise _Unsupported("mixed array")
                keyed = False
                items.append(val)
            if self.peek()[1] == ",":
                self.take(",")
        self.take("]")
        return dict(items) if keyed else items


def _split_stmts(b: str):
    """Top-level `;`-separated statements, ignoring `;` inside string literals."""
    out, cur, q, i = [], [], None, 0
    while i < len(b):
        c = b[i]
        if q:
            cur.append(c)
            if c == "\\" and i + 1 < len(b):
                cur.append(b[i + 1])
                i += 2
                continue
            if c == q:
                q = None
        elif c in "'\"":
            q = c
            cur.append(c)
        elif c == ";":
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(c)
        i += 1
    if "".join(cur).strip():
        out.append("".join(cur).strip())
    return out


def _expr(src: str, params: list, env: dict):
    p = _P(src, params, env)
    v = p.value()
    if p.i != len(p.t):
        raise _Unsupported("trailing")
    return v


_IF = re.compile(r"\s*if\s*\(\s*\$(\w+)\s*(===?|!==?)\s*('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")\s*\)\s*\{([^{}]*)\}\s*", re.S)
_IFHAS = re.compile(r"\s*if\s*\(\s*(!?)\s*\$request->(has|filled|missing|boolean)\(\s*'(\w+)'\s*\)\s*\)\s*\{([^{}]*)\}\s*", re.S)
_ONE = r"!?\s*\$request->(?:has|filled|missing|boolean)\(\s*'\w+'\s*\)"
_IFMULTI = re.compile(r"\s*if\s*\(\s*(" + _ONE + r"(?:\s*(?:&&|\|\|)\s*" + _ONE + r")+)\s*\)\s*\{([^{}]*)\}\s*", re.S)
_ATOM = re.compile(r"(&&|\|\|)?\s*(!?)\s*\$request->(has|filled|missing|boolean)\(\s*'(\w+)'\s*\)")
_ELSE = re.compile(r"\s*else\s*\{([^{}]*)\}\s*$", re.S)


_TOK = re.compile(r"\s*(&&|\|\||!|\(|\)|\$request->(has|filled|missing|boolean)\(\s*'(\w+)'\s*\)|\$(?!request\b)(\w+)\s*(===?|!==?)\s*'([^'\\]*)'|\$request->input\(\s*'(\w+)'\s*\)\s*(===?|!==?)\s*'([^'\\]*)')")


def _cond_tokens(s: str, params=()):
    """Tokenize `$request->has/filled` atoms joined by &&, ||, ! and parentheses into ifcond atoms
    (join, negate, kind, key); kind '(' / ')' are grouping marks. None when anything else appears."""
    out, i, j, neg, depth, want_atom = [], 0, "", False, 0, True
    while i < len(s):
        if not s[i:].strip():
            break
        m = _TOK.match(s, i)
        if not m:
            return None
        t, i = m.group(1), m.end()
        if want_atom:
            if t == "!":
                neg = not neg
            elif t == "(":
                out.append((j, neg, "(", "")); j, neg, depth = "", False, depth + 1
            elif m.group(2):
                out.append((j, neg, m.group(2), m.group(3))); j, neg, want_atom = "", False, False
            elif m.group(4):
                if m.group(4) not in params:
                    return None
                n2 = neg != m.group(5).startswith("!")
                out.append((j, n2, "peq" if m.group(5) in ("===", "!==") else "lpeq", m.group(4) + "\0" + m.group(6))); j, neg, want_atom = "", False, False
            elif m.group(7):
                n2 = neg != m.group(8).startswith("!")
                out.append((j, n2, "eq" if m.group(8) in ("===", "!==") else "leq", m.group(7) + "\0" + m.group(9))); j, neg, want_atom = "", False, False
            else:
                return None
        else:
            if t in ("&&", "||"):
                j, want_atom = t, True
            elif t == ")" and depth > 0:
                out.append(("", False, ")", "")); depth -= 1
            else:
                return None
    return out if depth == 0 and not want_atom and out else None


def _if_paren(b: str):
    """Split `if (COND) {THEN} REST` with balanced parentheses in COND; else None."""
    m = re.match(r"\s*if\s*\(", b)
    if not m:
        return None
    i, depth = m.end(), 1
    while i < len(b) and depth:
        depth += {"(": 1, ")": -1}.get(b[i], 0); i += 1
    if depth:
        return None
    m2 = re.match(r"\s*\{([^{}]*)\}\s*", b[i:], re.S)
    return (b[m.end():i - 1], m2.group(1), b[i + m2.end():]) if m2 else None


_MULTI = re.compile(r"\$request->(hasAny|anyFilled|has|filled)\(\s*\[([^\]]*)\]\s*\)")


def _expand_multi(b: str) -> str:
    """Rewrite array forms into single-key atoms: has([..]) / filled([..]) = all (&&),
    hasAny([..]) / anyFilled([..]) = any (||)."""
    def rep(m):
        keys = re.findall(r"'(\w+)'", m.group(2))
        if not keys or re.sub(r"'\w+'|[\s,]", "", m.group(2)):
            return m.group(0)
        kind = "has" if m.group(1) in ("has", "hasAny") else "filled"
        op = " || " if m.group(1) in ("hasAny", "anyFilled") else " && "
        return "(" + op.join("$request->%s('%s')" % (kind, k) for k in keys) + ")"
    return _MULTI.sub(rep, b)


def _elseif(rest: str) -> str:
    """`elseif (...)` / `else if (...)` after a branch: the rest is just another if."""
    return re.sub(r"^\s*else\s*if\b|^\s*elseif\b", "if", rest, count=1)


def translate(body: str, params: list):
    """('json', value) / ('text', parts) for a body made only of simple local assignments
    (`$x = EXPR;`) followed by one `return EXPR;`; or ('if', param, negate, literal, then, else) for
    `if ($param == 'lit') { ... } [else { ... }]` on a route parameter followed by the rest. Else None."""
    b = _expand_multi(_strip_comments(body).strip())
    vm = re.match(r"\$request\s*->\s*validate\(\s*(\[(?:[^\[\]]|\[[^\[\]]*\])*\])\s*\)\s*;", b, re.S)
    if vm:
        # $request->validate([...]) with simple string rules: on failure back() with the errors and the input
        # (passwords not flashed), like Laravel; otherwise the rest of the body runs.
        rules = _php_array(vm.group(1))
        if not isinstance(rules, dict) or not rules:
            return None
        out = []
        for k, v in rules.items():
            rs = v.split("|") if isinstance(v, str) else v
            if not isinstance(rs, list) or not all(isinstance(r, str) and re.fullmatch(r"required|string|numeric|integer|nullable|email|confirmed|alpha|alpha_num|boolean|accepted|url|lowercase|uppercase|(?:min|max|size|digits):\d+|(?:between|digits_between):\d+,\d+|(?:not_in|in|starts_with|ends_with):[\w.-]+(?:,[\w.-]+)*|(?:same|different):[\w.-]+", r) for r in rs):
                return None
            out.append((k, rs))
        inner = translate(b[vm.end():], params)
        return None if inner is None else ("valid", out, inner)
    m = _IF.match(b)
    if m and m.group(1) in params:
        lit = _P(m.group(3), params, {}).value()
        then = translate(m.group(4), params)
        rest = b[m.end():]
        rest = _elseif(rest)
        em = _ELSE.fullmatch(rest) if rest.strip().startswith("else") else None
        other = translate(em.group(1), params) if em else translate(rest, params)
        if then is None or other is None or lit[0] != "text" or any(k != "lit" for k, _ in lit[1]):
            return None
        if m.group(2) in ("==", "!="):
            # loose == / != on a route parameter: PHP numeric-string comparison
            return ("ifcond", [("", m.group(2).startswith("!"), "lpeq", m.group(1) + "\0" + "".join(v for _, v in lit[1]))], then, other)
        return ("if", m.group(1), m.group(2).startswith("!"), "".join(v for _, v in lit[1]), then, other)
    m = _IFMULTI.match(b)
    if m:
        then = translate(m.group(2), params)
        rest = b[m.end():]
        rest = _elseif(rest)
        em = _ELSE.fullmatch(rest) if rest.strip().startswith("else") else None
        other = translate(em.group(1), params) if em else translate(rest, params)
        if then is None or other is None:
            return None
        atoms = [(j or "", n == "!", k, key) for j, n, k, key in _ATOM.findall(m.group(1))]
        return ("ifcond", atoms, then, other)
    pm = _if_paren(b)
    toks = _cond_tokens(pm[0], params) if pm and ("(" in re.sub(r"->(?:has|filled|missing|boolean|input)\(", "", pm[0]) or "->input(" in pm[0] or re.search(r"\$(?!request\b)\w+\s*[=!]=", pm[0])) else None
    if toks:
        then = translate(pm[1], params)
        rest = _elseif(pm[2])
        em = _ELSE.fullmatch(rest) if rest.strip().startswith("else") else None
        other = translate(em.group(1), params) if em else translate(rest, params)
        if then is None or other is None:
            return None
        return ("ifcond", toks, then, other)
    m = _IFHAS.match(b)
    if m:
        then = translate(m.group(4), params)
        rest = b[m.end():]
        rest = _elseif(rest)
        em = _ELSE.fullmatch(rest) if rest.strip().startswith("else") else None
        other = translate(em.group(1), params) if em else translate(rest, params)
        if then is None or other is None:
            return None
        return ("ifhas", m.group(2), m.group(3), m.group(1) == "!", then, other)
    stmts = _split_stmts(_strip_comments(body).strip())
    if not stmts:
        return None
    env = {}
    try:
        for st in stmts[:-1]:
            m = re.fullmatch(r"\$(\w+)\s*=\s*(.+)", st, re.S)
            if not m or m.group(1) in params or m.group(1) == "this":
                return None
            env[m.group(1)] = _expr(m.group(2), params, env)
        ab = re.fullmatch(r"(?:return\s+)?abort\(\s*([1-5]\d\d)\s*(?:,\s*('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")\s*)?\)", stmts[-1], re.S)
        if ab:
            msg = "".join(v for _, v in _P(ab.group(2), params, env).value()[1]) if ab.group(2) else ""
            return ("abort", int(ab.group(1)), msg)
        bw = re.fullmatch(r"return\s+(?:back\(\s*\)|redirect\(\s*\)\s*->\s*back\(\s*\)|redirect\(\s*'(/[\w./-]*)'\s*\))((?:\s*->\s*with\(\s*'([\w.-]+)'\s*,\s*((?:'[^'\\]*'|(?:(?:strtoupper|strtolower|trim|ucfirst|ucwords|lcfirst|strrev|ltrim|rtrim)\(\s*){0,3}(?:\$request\s*->\s*input\(\s*'[\w.-]+'\s*\)|\$\w+)(?:\s*\)){0,3})(?:\s*\.\s*(?:'[^'\\]*'|(?:(?:strtoupper|strtolower|trim|ucfirst|ucwords|lcfirst|strrev|ltrim|rtrim)\(\s*){0,3}(?:\$request\s*->\s*input\(\s*'[\w.-]+'\s*\)|\$\w+)(?:\s*\)){0,3}))*)\s*\))+)", stmts[-1], re.S)
        if bw:
            # redirect('/path')->with(...) goes to the literal path; back() to the Referer. Each ->with('k', v) takes a
            # literal, $request->input('x') (run-time value) or a route parameter.
            items = []
            for wm in re.finditer(r"\s*->\s*with\(\s*'([\w.-]+)'\s*,\s*((?:'[^'\\]*'|(?:(?:strtoupper|strtolower|trim|ucfirst|ucwords|lcfirst|strrev|ltrim|rtrim)\(\s*){0,3}(?:\$request\s*->\s*input\(\s*'[\w.-]+'\s*\)|\$\w+)(?:\s*\)){0,3})(?:\s*\.\s*(?:'[^'\\]*'|(?:(?:strtoupper|strtolower|trim|ucfirst|ucwords|lcfirst|strrev|ltrim|rtrim)\(\s*){0,3}(?:\$request\s*->\s*input\(\s*'[\w.-]+'\s*\)|\$\w+)(?:\s*\)){0,3}))*)\s*\)", bw.group(2)):
                # 'a' . $id . $request->input('x'): concatenation of literals, route parameters and request values.
                parts = []
                for am in re.finditer(r"'([^'\\]*)'|((?:(?:strtoupper|strtolower|trim|ucfirst|ucwords|lcfirst|strrev|ltrim|rtrim)\(\s*){0,3})(?:\$request\s*->\s*input\(\s*'([\w.-]+)'\s*\)|\$(\w+))(?:\s*\)){0,3}", wm.group(2)):
                    if am.group(4) and am.group(4) not in params:
                        return None
                    a = ("param", am.group(4)) if am.group(4) else (am.group(1) if am.group(3) is None else ("in", am.group(3)))
                    # strtoupper/strtolower/trim/ucfirst around one value
                    fns = re.findall(r"(strtoupper|strtolower|trim|ucfirst|ucwords|lcfirst|strrev|ltrim|rtrim)\(", am.group(2) or "")
                    if am.group(1) is None and am.group(0).count(")") - am.group(0).count("(") != 0:
                        return None
                    for f in reversed(fns):
                        a = ("fn", f, a)
                    parts.append(a)
                if any(not isinstance(x, str) and x[0] == "fn" for x in parts) and len(parts) == 1:
                    parts.append("")
                items.append((wm.group(1), parts[0] if len(parts) == 1 else ("cat", parts)))
            return ("backw", items, bw.group(1))
        bx = re.fullmatch(r"return\s+(?:back\(\s*\)|redirect\(\s*\)\s*->\s*back\(\s*\))((?:\s*->\s*with(?:Input|Errors)\((?:[^()]|\([^()]*\))*\))+)", stmts[-1], re.S)
        if bx and "withErrors" in bx.group(1):
            # withErrors(['k' => 'msg', ...]) with literal messages: flashed in the rporea_err cookie for @error / $errors->first().
            inp, errs = None, None
            for cm in re.finditer(r"->\s*with(Input|Errors)\(((?:[^()]|\([^()]*\))*)\)", bx.group(1)):
                a = cm.group(2).strip()
                if cm.group(1) == "Errors":
                    e = _php_array(a) if a.startswith("[") else None
                    if not isinstance(e, dict) or not e or not all(isinstance(v, str) or (isinstance(v, list) and v and all(isinstance(x, str) for x in v)) for v in e.values()):
                        return None
                    errs = {k: (v if isinstance(v, list) else [v]) for k, v in e.items()}
                elif not a:
                    inp = ("all",)
                else:
                    om = re.fullmatch(r"\$request\s*->\s*(only|except)\(\s*\[([^\]]*)\]\s*\)", a)
                    keys = [x.strip() for x in om.group(2).split(",") if x.strip()] if om else None
                    if not om or not all(re.fullmatch(r"'[\w.-]+'|\"[\w.-]+\"", k) for k in keys):
                        return None
                    inp = (om.group(1), [k[1:-1] for k in keys])
            return ("backx", inp, errs)
        bk = re.fullmatch(r"return\s+(?:back\(\s*\)|redirect\(\s*\)\s*->\s*back\(\s*\))(\s*->\s*withInput\(\s*(?:\$request\s*->\s*(only|except)\(\s*\[([^\]]*)\]\s*\)\s*)?\))?", stmts[-1])
        if bk:
            # withInput(): the request input is flashed to the next request in the rporea_old cookie (read by old()).
            # withInput($request->only([...])) / ->except([...]) flash only the chosen keys.
            if not bk.group(1):
                return ("back",)
            if bk.group(2):
                keys = [x.strip() for x in bk.group(3).split(",") if x.strip()]
                if not all(re.fullmatch(r"'[\w.-]+'|\"[\w.-]+\"", k) for k in keys):
                    return None
                return ("back", "input", bk.group(2), [k[1:-1] for k in keys])
            return ("back", "input")
        rr = re.fullmatch(r"return\s+(?:redirect\(\s*\)\s*->\s*route|to_route)\(\s*('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")\s*(?:,\s*\[([^\]]*)\])?\s*\)", stmts[-1], re.S)
        if rr:
            args = []
            if rr.group(2):
                for kv in [x for x in rr.group(2).split(",") if x.strip()]:
                    mm = re.fullmatch(r"\s*'(\w+)'\s*=>\s*(?:\$(\w+)|'([^'\\]*)')\s*", kv)
                    if not mm or (mm.group(2) and mm.group(2) not in params):
                        return None
                    args.append((mm.group(1), ("param", mm.group(2)) if mm.group(2) else ("lit", mm.group(3))))
            return ("routeredir", _unquote(rr.group(1)), args)
        rw = re.fullmatch(r"(return\s+redirect\(\s*(?:'[^'\\]*'|\"[^\"\\$]*\")\s*\))\s*->\s*(withInput\(.*\))", stmts[-1], re.S)
        if rw:
            to = translate(rw.group(1) + ";", params)
            flash = translate("return back()->" + rw.group(2) + ";", params)
            if not to or to[0] != "redirect" or not flash or flash[0] != "back":
                return None
            return ("goto", to[1], flash)
        rd = re.fullmatch(r"return\s+redirect\(\s*('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")\s*\)(?:\s*->\s*to\(\s*('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\")\s*\))?", stmts[-1], re.S)
        if rd:
            target = rd.group(1) if rd.group(1) else rd.group(2)
            parts = _P(target, params, env).value()
            if parts[0] != "text" or any(k != "lit" for k, _ in parts[1]):
                return None
            return ("redirect", "".join(v for _, v in parts[1]))
        m = re.fullmatch(r"return\s+(.+)", stmts[-1], re.S)
        if not m:
            return None
        return _expr(m.group(1), params, env)
    except (_Unsupported, StopIteration, ValueError, UnicodeError):
        return None


# --- route collection and Rust emission -----------------------------------------------------

def _has_rs(kind: str, key: str) -> str:
    if kind == "has":
        return "input.contains_key(%s)" % _rs_str(key)
    if kind == "peq":
        k, v = key.split("\0", 1)
        return "(params.get(%s).unwrap_or(\"\") == %s)" % (_rs_str(k), _rs_str(v))
    if kind in ("leq", "lpeq"):
        # PHP 8 loose ==: numeric strings compare as numbers, null == '', bools by truthiness.
        k, v = key.split("\0", 1)
        if kind == "lpeq":
            return "php_loose_eq(params.get(%s).map(|s| serde_json::Value::String(s.to_string())).as_ref(), %s)" % (_rs_str(k), _rs_str(v))
        return "php_loose_eq(input.get(%s), %s)" % (_rs_str(k), _rs_str(v))
    if kind == "eq":
        # Form and JSON strings compare as text; other JSON values never equal a string literal.
        k, v = key.split("\0", 1)
        return "(input.get(%s).and_then(|v| v.as_str()) == Some(%s))" % (_rs_str(k), _rs_str(v))
    if kind == "boolean":
        # Laravel boolean(): true for 1, "1", true, "true", "on", "yes"; anything else false.
        return "input.get(%s).is_some_and(|v| match v { serde_json::Value::Bool(b) => *b, serde_json::Value::Number(n) => n.as_i64() == Some(1), serde_json::Value::String(t) => matches!(t.to_ascii_lowercase().as_str(), \"1\" | \"true\" | \"on\" | \"yes\"), _ => false })" % _rs_str(key)
    if kind == "missing":
        return "!input.contains_key(%s)" % _rs_str(key)
    return "input.get(%s).is_some_and(|v| !matches!(v, serde_json::Value::Null) && v.as_str().map_or(true, |t| !t.trim().is_empty()))" % _rs_str(key)


def _leaf_rs(tr) -> str:
    if tr[0] == "raw":  # pre-rendered by rsemit (Flask/Bottle/Perl)
        return tr[1]
    if tr[0] == "hdr":
        sets = " ".join("r.headers_mut().insert(%s, %s.parse().unwrap());" % (_rs_str(k.lower()), _rs_str(v)) for k, v in tr[1])
        return "{ let mut r = { %s }; %s r }" % (_leaf_rs(tr[2]), sets)
    if tr[0] == "status":
        return "{ let mut r = { %s }; *r.status_mut() = StatusCode::from_u16(%d).unwrap(); r }" % (_leaf_rs(tr[2]), tr[1])
    if tr[0] == "backw":
        def _v(v):
            if isinstance(v, str):
                return "serde_json::Value::String(%s.to_string())" % _rs_str(v)
            if v[0] == "in":
                return "input.get(%s).cloned().unwrap_or(serde_json::Value::Null)" % _rs_str(v[1])
            if v[0] == "cat":
                def _t(x):
                    if not isinstance(x, str) and x[0] == "fn":
                        f = {"strtoupper": "s2.to_uppercase()", "strtolower": "s2.to_lowercase()", "trim": "s2.trim().to_string()", "ltrim": "s2.trim_start().to_string()", "rtrim": "s2.trim_end().to_string()", "strrev": "s2.chars().rev().collect::<String>()", "lcfirst": "{ let mut c = s2.chars(); match c.next() { Some(h) => h.to_lowercase().collect::<String>() + c.as_str(), None => String::new() } }", "ucwords": "{ let mut o = String::new(); let mut up = true; for ch in s2.chars() { if up { o.extend(ch.to_uppercase()); } else { o.push(ch); } up = ch.is_whitespace(); } o }", "ucfirst": "{ let mut c = s2.chars(); match c.next() { Some(h) => h.to_uppercase().collect::<String>() + c.as_str(), None => String::new() } }"}[x[1]]
                        return "{ let mut s2 = String::new(); { let s = &mut s2; %s } s.push_str(&%s); }" % (_t(x[2]).replace("s.push_str", "s.push_str"), f)
                    if isinstance(x, str):
                        return "s.push_str(%s);" % _rs_str(x)
                    if x[0] == "in":
                        return "s.push_str(&input.get(%s).map(|v| match v { serde_json::Value::String(t) => t.clone(), serde_json::Value::Null => String::new(), o => o.to_string() }).unwrap_or_default());" % _rs_str(x[1])
                    return "s.push_str(params.get(%s).unwrap_or(\"\"));" % _rs_str(x[1])
                return "{ let mut s = String::new(); %s serde_json::Value::String(s) }" % " ".join(_t(x) for x in v[1])
            return "serde_json::Value::String(params.get(%s).unwrap_or(\"\").to_string())" % _rs_str(v[1])
        fl = " ".join("m.insert(%s.to_string(), %s);" % (_rs_str(k), _v(v)) for k, v in tr[1])
        loc = "%s.parse().unwrap()" % _rs_str(tr[2]) if tr[2] else "back_referer.parse().unwrap_or_else(|_| \"/\".parse().unwrap())"
        return "{ let mut m = serde_json::Map::new(); %s let mut r = hyper_compat::html_response(StatusCode::FOUND, String::new()); r.headers_mut().insert(\"location\", %s); r.headers_mut().append(\"set-cookie\", flash_cookie(\"rporea_flash\", &serde_json::Value::Object(m).to_string()).parse().unwrap()); r }" % (fl, loc)
    if tr[0] == "valid":
        arr = ", ".join("(%s, &[%s][..])" % (_rs_str(k), ", ".join(_rs_str(r) for r in rs)) for k, rs in tr[1])
        back = "let mut r = hyper_compat::html_response(StatusCode::FOUND, String::new()); r.headers_mut().insert(\"location\", back_referer.parse().unwrap_or_else(|_| \"/\".parse().unwrap())); let kept: std::collections::HashMap<String, serde_json::Value> = input.iter().filter(|(k, _)| !matches!(k.as_str(), \"password\" | \"password_confirmation\" | \"current_password\")).map(|(k, v)| (k.clone(), v.clone())).collect(); r.headers_mut().append(\"set-cookie\", flash_old_cookie(&kept).parse().unwrap()); r.headers_mut().append(\"set-cookie\", flash_cookie(\"rporea_err\", &serde_json::to_string(&errs).unwrap_or_default()).parse().unwrap()); r"
        return "{ let rules: &[(&str, &[&str])] = &[%s]; let mut errs: Vec<(String, Vec<String>)> = Vec::new(); for (k, rs) in rules { let m = validate_field(&input, k, rs); if !m.is_empty() { errs.push((k.to_string(), m)); } } if !errs.is_empty() { %s } else { %s } }" % (arr, back, _leaf_rs(tr[2]))
    if tr[0] == "backx":
        inp, errs = tr[1], tr[2]
        code = "let mut r = hyper_compat::html_response(StatusCode::FOUND, String::new()); r.headers_mut().insert(\"location\", back_referer.parse().unwrap_or_else(|_| \"/\".parse().unwrap()));"
        if inp:
            if inp[0] == "all":
                code += " r.headers_mut().append(\"set-cookie\", flash_old_cookie(&input).parse().unwrap());"
            else:
                code += " { let keys: &[&str] = &[%s]; let picked: std::collections::HashMap<String, serde_json::Value> = input.iter().filter(|(k, _)| %skeys.contains(&k.as_str())).map(|(k, v)| (k.clone(), v.clone())).collect(); r.headers_mut().append(\"set-cookie\", flash_old_cookie(&picked).parse().unwrap()); }" % (", ".join(_rs_str(k) for k in inp[1]), "" if inp[0] == "only" else "!")
        code += " r.headers_mut().append(\"set-cookie\", flash_cookie(\"rporea_err\", %s).parse().unwrap());" % _rs_str(json.dumps([[k, v] for k, v in errs.items()], ensure_ascii=False))
        return "{ %s r }" % code
    if tr[0] == "back" and len(tr) > 2:
        keep = "" if tr[2] == "only" else "!"
        return "{ let keys: &[&str] = &[%s]; let picked: std::collections::HashMap<String, serde_json::Value> = input.iter().filter(|(k, _)| %skeys.contains(&k.as_str())).map(|(k, v)| (k.clone(), v.clone())).collect(); let mut r = hyper_compat::html_response(StatusCode::FOUND, String::new()); r.headers_mut().insert(\"location\", back_referer.parse().unwrap_or_else(|_| \"/\".parse().unwrap())); r.headers_mut().insert(\"set-cookie\", flash_old_cookie(&picked).parse().unwrap()); r }" % (", ".join(_rs_str(k) for k in tr[3]), keep)
    if tr[0] == "back" and len(tr) > 1:
        return "{ let mut r = hyper_compat::html_response(StatusCode::FOUND, String::new()); r.headers_mut().insert(\"location\", back_referer.parse().unwrap_or_else(|_| \"/\".parse().unwrap())); r.headers_mut().insert(\"set-cookie\", flash_old_cookie(&input).parse().unwrap()); r }"
    if tr[0] == "back":
        return "{ let mut r = hyper_compat::html_response(StatusCode::FOUND, String::new()); r.headers_mut().insert(\"location\", back_referer.parse().unwrap_or_else(|_| \"/\".parse().unwrap())); r }"
    if tr[0] == "redirectp":
        def rp(k, v):
            if k == "lit":
                return "s.push_str(%s);" % _rs_str(v)
            if k == "penc":  # RFC 3986 percent-encoding of a route parameter used as a query value
                return "for b in form_decode(params.get(%s).unwrap_or(\"\")).bytes() { if b.is_ascii_alphanumeric() || b\"-._~\".contains(&b) { s.push(b as char) } else { s.push_str(&format!(\"%%{:02X}\", b)) } }" % _rs_str(v)
            return "s.push_str(params.get(%s).unwrap_or(\"\"));" % _rs_str(v)
        pieces = " ".join(rp(k, v) for k, v in tr[1])
        return "{ let mut s = String::new(); %s let mut r = hyper_compat::html_response(StatusCode::FOUND, String::new()); r.headers_mut().insert(\"location\", s.parse().unwrap_or_else(|_| \"/\".parse().unwrap())); r }" % pieces
    if tr[0] == "goto":
        return "{ let mut r = %s; r.headers_mut().insert(\"location\", %s.parse().unwrap()); r }" % (_leaf_rs(tr[2]), _rs_str(tr[1]))
    if tr[0] == "redirect":
        return "{ let mut r = hyper_compat::html_response(StatusCode::FOUND, String::new()); r.headers_mut().insert(\"location\", %s.parse().unwrap()); r }" % _rs_str(tr[1])
    if tr[0] == "abort":
        return "hyper_compat::html_response(StatusCode::from_u16(%d).unwrap(), %s.to_string())" % (tr[1], _rs_str(tr[2]))
    if tr[0] == "ifcond":
        # PHP and Rust share && over || precedence, so the chain is emitted as written.
        cond = " ".join(")" if k == ")" else ("%s %s%s" % (j, "!" if n else "", "(" if k == "(" else _has_rs(k, key))).strip() for j, n, k, key in tr[1])
        return "if %s { %s } else { %s }" % (cond, _leaf_rs(tr[2]), _leaf_rs(tr[3]))
    if tr[0] == "ifhas":
        cond = _has_rs(tr[1], tr[2])
        return "if %s%s { %s } else { %s }" % ("!" if tr[3] else "", cond, _leaf_rs(tr[4]), _leaf_rs(tr[5]))
    if tr[0] == "if":
        cmp_ = "!=" if tr[2] else "=="
        return "if params.get(%s).unwrap_or(\"\") %s %s { %s } else { %s }" % (_rs_str(tr[1]), cmp_, _rs_str(tr[3]), _leaf_rs(tr[4]), _leaf_rs(tr[5]))
    if tr[0] == "input_all":
        if len(tr) == 1:
            return "hyper_compat::json_response(StatusCode::OK, &input)"
        keys = ", ".join(_rs_str(k) for k in tr[2])
        keep = "" if tr[1] == "only" else "!"
        return "{ let keys: &[&str] = &[%s]; let picked: std::collections::HashMap<&String, &serde_json::Value> = input.iter().filter(|(k, _)| %skeys.contains(&k.as_str())).collect(); hyper_compat::json_response(StatusCode::OK, &picked) }" % (keys, keep)
    if tr[0] == "json":
        return "hyper_compat::json_response(StatusCode::OK, &serde_json::from_str::<serde_json::Value>(%s).unwrap())" % _rs_str(json.dumps(tr[1], ensure_ascii=False))
    def piece(k, v):
        if k == "lit":
            return "s.push_str(%s);" % _rs_str(v)
        if k == "query":
            return "s.push_str(&input.get(%s).map(|v| match v { serde_json::Value::String(t) => t.clone(), o => o.to_string() }).unwrap_or_else(|| %s.to_string()));" % (_rs_str(v[0]), _rs_str(v[1]))
        if k == "param_esc":
            # a route parameter shown by {{ }}: percent-decoded ('+' stays '+' in a path), then HTML-escaped
            return "s.push_str(&form_decode(&params.get(%s).unwrap_or(\"\").replace('+', \"%%2B\")).replace('&', \"&amp;\").replace('<', \"&lt;\").replace('>', \"&gt;\").replace('\"', \"&quot;\").replace('\\'', \"&#039;\"));" % _rs_str(v)
        if k == "query_esc":
            return "s.push_str(&input.get(%s).map(|v| match v { serde_json::Value::String(t) => t.clone(), o => o.to_string() }).unwrap_or_else(|| %s.to_string()).replace('&', \"&amp;\").replace('<', \"&lt;\").replace('>', \"&gt;\").replace('\"', \"&quot;\").replace('\\'', \"&#039;\"));" % (_rs_str(v[0]), _rs_str(v[1]))
        return "s.push_str(params.get(%s).unwrap_or(\"\"));" % _rs_str(v)
    esc = ".replace('&', \"&amp;\").replace('<', \"&lt;\").replace('>', \"&gt;\").replace('\"', \"&quot;\").replace('\\'', \"&#039;\")"
    def piece_old(k, v):
        if k == "err_first":
            return "s.push_str(&err_first(&errs, %s)%s);" % (_rs_str(v), esc)
        if k == "err_blk":
            inner = " ".join("s.push_str(%s);" % _rs_str(x) if kk == "lit" else "s.push_str(&message%s);" % esc for kk, x in v[1])
            return "if let Some(message) = errs_get(&errs, %s) { %s }" % (_rs_str(v[0]), inner)
        if k == "sess_if":
            # PHP truthiness of the flashed value: missing, "", "0" are false.
            return "if sess.get(%s).is_some_and(|v| match v { serde_json::Value::String(t) => !t.is_empty() && t != \"0\", serde_json::Value::Null => false, serde_json::Value::Bool(b) => *b, _ => true }) { %s } else { %s }" % (_rs_str(v[0]), " ".join(piece_old(a, b) for a, b in v[1]), " ".join(piece_old(a, b) for a, b in v[2]))
        if k == "env_if":
            # @env / @production: APP_ENV at run time, "production" when unset (Laravel's default).
            return "if [%s].contains(&std::env::var(\"APP_ENV\").unwrap_or_else(|_| \"production\".to_string()).as_str()) { %s } else { %s }" % (", ".join(_rs_str(x) for x in v[0]), " ".join(piece_old(a, b) for a, b in v[1]), " ".join(piece_old(a, b) for a, b in v[2]))
        if k == "date_fmt":
            # date('Y-m-d H:i:s') / now()->year at run time, UTC (Laravel's default app timezone)
            fmt, off = v
            code = ["{ let t = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map(|d| d.as_secs() as i64).unwrap_or(0) + %d;" % off,
                    "let (dd, sod) = (t.div_euclid(86400), t.rem_euclid(86400)); let z = dd + 719468; let era = z.div_euclid(146097); let doe = z - era * 146097;",
                    "let yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365; let doy = doe - (365 * yoe + yoe / 4 - yoe / 100); let mp = (5 * doy + 2) / 153;",
                    "let day = doy - (153 * mp + 2) / 5 + 1; let mon = if mp < 10 { mp + 3 } else { mp - 9 }; let year = yoe + era * 400 + if mon <= 2 { 1 } else { 0 };",
                    "let (hh, mi, ss) = (sod / 3600, sod % 3600 / 60, sod % 60); let wd = (dd + 4).rem_euclid(7); let h12 = if hh % 12 == 0 { 12 } else { hh % 12 };",
                    "const DN: [&str; 7] = [\"Sunday\", \"Monday\", \"Tuesday\", \"Wednesday\", \"Thursday\", \"Friday\", \"Saturday\"];",
                    "const MN: [&str; 12] = [\"January\", \"February\", \"March\", \"April\", \"May\", \"June\", \"July\", \"August\", \"September\", \"October\", \"November\", \"December\"];",
                    "let _ = (year, mon, day, hh, mi, ss, wd, h12, DN, MN);"]
            for ch in fmt:
                code.append({"Y": 's.push_str(&year.to_string());', "y": 's.push_str(&format!("{:02}", year % 100));',
                             "m": 's.push_str(&format!("{:02}", mon));', "n": 's.push_str(&mon.to_string());',
                             "d": 's.push_str(&format!("{:02}", day));', "j": 's.push_str(&day.to_string());',
                             "H": 's.push_str(&format!("{:02}", hh));', "G": 's.push_str(&hh.to_string());',
                             "i": 's.push_str(&format!("{:02}", mi));', "s": 's.push_str(&format!("{:02}", ss));',
                             "D": 's.push_str(&DN[wd as usize][..3]);', "l": 's.push_str(DN[wd as usize]);',
                             "N": 's.push_str(&(if wd == 0 { 7 } else { wd }).to_string());', "w": 's.push_str(&wd.to_string());',
                             "M": 's.push_str(&MN[(mon - 1) as usize][..3]);', "F": 's.push_str(MN[(mon - 1) as usize]);',
                             "g": 's.push_str(&h12.to_string());', "h": 's.push_str(&format!("{:02}", h12));',
                             "A": 's.push_str(if hh < 12 { "AM" } else { "PM" });', "\u00b5": 's.push_str(&mi.to_string());', "\u00b6": 's.push_str(&ss.to_string());', "a": 's.push_str(if hh < 12 { "am" } else { "pm" });'}.get(ch, "s.push_str(%s);" % _rs_str(_html_esc(ch))))
            return " ".join(code) + " }"
        if k in ("env_esc", "env_raw"):
            # env('X', 'default') read at run time (config values backed by .env)
            eesc = ".replace('&', \"&amp;\").replace('<', \"&lt;\").replace('>', \"&gt;\").replace('\"', \"&quot;\").replace('\\'', \"&#039;\")" if k == "env_esc" else ""
            return "s.push_str(&std::env::var(%s).unwrap_or_else(|_| %s.to_string())%s);" % (_rs_str(v[0]), _rs_str(v[1]), eesc)
        if k == "sess_esc":
            # session('k', 'default'): the default when nothing was flashed.
            return "s.push_str(&sess.get(%s).map(|v| match v { serde_json::Value::String(t) => t.clone(), o => o.to_string() }).unwrap_or_else(|| %s.to_string())%s);" % (_rs_str(v[0]), _rs_str(v[1]), esc)
        if k == "csrf":
            return "s.push_str(&csrf_tok);"
        if k == "err_all":
            inner = " ".join("s.push_str(%s);" % _rs_str(x) if kk == "lit" else "s.push_str(&message%s);" % esc for kk, x in v)
            return "for message in errs_all(&errs) { %s }" % inner
        if k == "err_if":
            cond = "!errs.is_empty()" if not v[0] else "errs_get(&errs, %s).is_some()" % _rs_str(v[0])
            return "if %s { %s } else { %s }" % (cond, " ".join(piece_old(a, b) for a, b in v[1]), " ".join(piece_old(a, b) for a, b in v[2]))
        if k == "old_esc":
            return "s.push_str(&old.get(%s).map(|v| match v { serde_json::Value::String(t) => t.clone(), o => o.to_string() }).unwrap_or_else(|| %s.to_string()).replace('&', \"&amp;\").replace('<', \"&lt;\").replace('>', \"&gt;\").replace('\"', \"&quot;\").replace('\\'', \"&#039;\"));" % (_rs_str(v[0]), _rs_str(v[1]))
        return piece(k, v)
    pieces = [piece_old(k, v) for k, v in tr[1]]
    def _kinds(ps):
        for k, v in ps:
            yield k
            if k in ("err_if", "sess_if", "env_if"):
                yield from _kinds(v[1])
                yield from _kinds(v[2])
    kinds = set(_kinds(tr[1]))
    uses_old = "old_esc" in kinds
    uses_err = bool(kinds & {"err_first", "err_blk", "err_all", "err_if"})
    uses_sess = bool(kinds & {"sess_esc", "sess_if"})
    if "csrf" in kinds:
        # Laravel csrf_token(): stable per browser; a new one is issued in the rporea_csrf cookie when missing.
        body = "{ let (csrf_tok, csrf_new) = csrf_token(&req); %s }"
        inner = view_body_nocsrf(tr, pieces, uses_old, uses_err, uses_sess)
        return "{ let (csrf_tok, csrf_new) = csrf_token(&req); " + inner.replace("hyper_compat::html_response(StatusCode::OK, s)", "{ let mut r0 = hyper_compat::html_response(StatusCode::OK, s); if csrf_new { r0.headers_mut().append(\"set-cookie\", format!(\"rporea_csrf={csrf_tok}; Path=/; HttpOnly; SameSite=Lax\").parse().unwrap()); } r0 }", 1) + " }"
    return view_body_nocsrf(tr, pieces, uses_old, uses_err, uses_sess)


def view_body_nocsrf(tr, pieces, uses_old, uses_err, uses_sess):
    if uses_sess:
        # session('k'): the value flashed by ->with('k', 'v') on the previous request (one request only).
        pieces.insert(0, "let sess = flashed(&req, \"rporea_flash\");")
    if uses_old or uses_err or uses_sess:
        # old() / @error: read the flashed data once, then expire the cookie (Laravel flash data lives for one request).
        pre = ("let old = old_input(&req); " if uses_old else "") + ("let errs = flashed_errs(&req); " if uses_err else "")
        clear = " ".join("r.headers_mut().append(\"set-cookie\", \"%s=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax\".parse().unwrap());" % c for c, u in (("rporea_old", uses_old), ("rporea_err", uses_err), ("rporea_flash", uses_sess)) if u)
        return "{ %slet mut s = String::new(); %s let mut r = hyper_compat::html_response(StatusCode::OK, s); %s r }" % (pre, " ".join(pieces), clear)
    return "{ let mut s = String::new(); %s hyper_compat::html_response(StatusCode::OK, s) }" % " ".join(pieces)


def _html_esc(x):
    import html as _h
    return _h.escape(x, quote=True).replace("&#x27;", "&#039;")  # htmlspecialchars(ENT_QUOTES)


def _verbatim(html: str) -> str:
    """@verbatim ... @endverbatim: the body is output as written. Its {{, {!! and @ are hidden behind
    placeholders before any Blade processing and restored just before the page is emitted."""
    return re.sub(r"@verbatim\b(.*?)@endverbatim\b",
                  lambda m: m.group(1).replace("{{", "\x00LB\x00").replace("{!!", "\x00LX\x00").replace("@", "\x00AT\x00"),
                  html, flags=re.S)


def _blade_layout(root: str, html, depth: int = 0):
    """Expand literal @include('v') and @extends('layout') + @section/@yield at convert time.
    A missing view, data arguments, or nesting deeper than 8 return None (the route stays a 501 TODO)."""
    import html as _h
    if html is None or depth > 8:
        return None
    def _load(name):
        f = os.path.join(root, "resources", "views", *name.split(".")) + ".blade.php"
        return open(f, encoding="utf-8").read() if os.path.exists(f) else None
    ext = re.search(r"@extends\(\s*(['\"])([\w.-]+)\1\s*\)", html)
    if ext:
        sec = {}
        for m in re.finditer(r"@section\(\s*(['\"])([\w.-]+)\1\s*,\s*(['\"])([^'\"]*)\3\s*\)", html):
            sec[m.group(2)] = m.group(4)
        for m in re.finditer(r"@section\(\s*(['\"])([\w.-]+)\1\s*\)(.*?)@(?:endsection|stop|show)\b", html, re.S):
            sec[m.group(2)] = m.group(3)
        # @push('x') ... @endpush blocks collect into the layout's @stack('x') in order.
        pushes = {}
        for m in re.finditer(r"@push\(\s*(['\"])([\w.-]+)\1\s*\)(.*?)@endpush\b", html, re.S):
            pushes.setdefault(m.group(2), []).append(m.group(3))
        # @prepend('x') ... @endprepend goes before the pushes (later prepends first, as in Laravel).
        pre = {}
        for m in re.finditer(r"@prepend\(\s*(['\"])([\w.-]+)\1\s*\)(.*?)@endprepend\b", html, re.S):
            pre.setdefault(m.group(2), []).insert(0, m.group(3))
        lay = _blade_layout(root, _load(ext.group(2)), depth + 1)
        if lay is None:
            return None
        # @section('x') default @show in the layout: the child's section replaces it, @parent keeps the default.
        def _show(m):
            if m.group(2) in sec:
                return sec[m.group(2)].replace("@parent", m.group(3))
            return m.group(3)
        lay = re.sub(r"@section\(\s*(['\"])([\w.-]+)\1\s*\)(.*?)@show\b", _show, lay, flags=re.S)
        lay = re.sub(r"@stack\(\s*(['\"])([\w.-]+)\1\s*\)", lambda m: "".join(pre.get(m.group(2), []) + pushes.get(m.group(2), [])), lay)
        # @hasSection('x') ... [@else ...] @endif, decided at convert time from the child's sections.
        # Balanced: count @if/@hasSection/@sectionMissing against @endif so nested @if stays intact
        # (the inner @if is then handled by the normal view pipeline).
        def _hs(t):
            tok = re.compile(r"@(?:(if|hasSection|sectionMissing)\b|(else)\b|(elseif)\b|(endif)\b)")
            while True:
                st = re.search(r"@(hasSection|sectionMissing)\(\s*(['\"])([\w.-]+)\2\s*\)", t)
                if not st:
                    return t
                depth, pos, els, end = 0, st.end(), None, None
                for m in tok.finditer(t, st.end()):
                    if m.group(1):
                        depth += 1
                    elif m.group(4):
                        if depth == 0:
                            end = m
                            break
                        depth -= 1
                    elif m.group(2) and depth == 0 and els is None:
                        els = m
                    elif m.group(3) and depth == 0:
                        return None
                if end is None:
                    return None
                body = t[st.end():(els.start() if els else end.start())]
                other = t[els.end():end.start()] if els else ""
                keep = (st.group(3) in sec) == (st.group(1) == "hasSection")
                t = t[:st.start()] + (body if keep else other) + t[end.end():]
        lay = _hs(lay)
        if lay is None:
            return None
        html = re.sub(r"@yield\(\s*(['\"])([\w.-]+)\1\s*(?:,\s*(['\"])([^'\"]*)\3\s*)?\)",
                      lambda m: sec.get(m.group(2), m.group(4) or ""), lay)
    else:
        # a layout itself: leave @yield for the child, nothing to do when used standalone
        html = re.sub(r"@yield\(\s*(['\"])([\w.-]+)\1\s*(?:,\s*(['\"])([^'\"]*)\3\s*)?\)", lambda m: m.group(4) or "", html) if depth == 0 else html
        if depth == 0:
            html = re.sub(r"@section\(\s*(['\"])([\w.-]+)\1\s*\)(.*?)@show\b", lambda m: m.group(3), html, flags=re.S)
            html = re.sub(r"@stack\(\s*(['\"])([\w.-]+)\1\s*\)", "", html)
    bad = chr(0) + "BAD" + chr(0)
    # @once ... @endonce: identical blocks kept only the first time in this view.
    seen = set()
    def _once(m):
        if m.group(1) in seen:
            return ""
        seen.add(m.group(1))
        return m.group(1)
    def _inc(m):
        v = _blade_layout(root, _load(m.group(2)), depth + 1)
        if v is None:
            return bad
        if m.group(3) is not None:
            # @include('v', ['k' => 'literal', ...]): literal strings only, substituted into {{ $k }} / {!! $k !!}.
            data = {}
            body = m.group(3).strip()
            ren = {}
            # value: a literal string, or $var with optional ['key'] / [0] lookups (e.g. $u['name'])
            # or one string function around such a value (e.g. ucfirst($u['name'])).
            _lk = r"\$\w+(?:\[(?:'[\w-]*'|\d+)\])*"
            _fx = _lk
            for _ in range(3):  # up to 3 nested string functions, e.g. strrev(strtoupper(trim($x)))
                _fx = r"(?:strtoupper|strtolower|ucfirst|ucwords|lcfirst|trim|strrev)\(\s*(?:" + _fx + r")\s*\)|" + _lk
            pair = (r"'(\w+)'\s*=>\s*(?:'([^'\\]*)'|(" + _fx + r"))\s*(?:,|$)")
            for kv in re.finditer(pair, body):
                if kv.group(3) is not None:
                    ren[kv.group(1)] = kv.group(3)
                else:
                    data[kv.group(1)] = kv.group(2)
            if re.sub(pair, "", body).strip():
                return bad
            # ['k' => $var]: the partial's $k becomes the parent's $var, so the normal view pipeline fills it.
            # $k['x'] on a value that is already a lookup chains naturally ($u['a']['x']).
            # A partial that binds $k itself (foreach ... as $k, @php $k =) is left as a TODO.
            for k, var in ren.items():
                if re.search(r"(?:\bas\s+\$%s\b|\$%s\s*=[^=>])" % (k, k), v):
                    return bad
                # a function-call value is only safe where $k stands alone (not $k['x'] / $k->x)
                if not var.startswith("$") and re.search(r"\$%s\s*(?:\[|->)" % k, v):
                    return bad
                v = re.sub(r"\$%s\b" % k, lambda _q: var, v)
            v = re.sub(r"\{\{\s*\$(\w+)\s*\}\}", lambda q: _h.escape(data[q.group(1)]) if q.group(1) in data else q.group(0), v)
            v = re.sub(r"\{!!\s*\$(\w+)\s*!!\}", lambda q: data[q.group(1)] if q.group(1) in data else q.group(0), v)
        return v
    # @includeWhen($b, 'v') / @includeUnless($b, 'v') become @if/@unless around a plain @include
    # (the condition is decided at run time by the normal view pipeline).
    html = re.sub(r"@include(When|Unless)\(\s*(\$\w+)\s*,\s*(['\"])([\w.-]+)\3\s*((?:,\s*\[[^\[\]]*\]\s*)?)\)",
                  lambda m: "@%s(%s)@include('%s'%s)@end%s" % ("if" if m.group(1) == "When" else "unless", m.group(2), m.group(4), m.group(5).rstrip(), "if" if m.group(1) == "When" else "unless"), html)
    # @includeFirst(['a', 'b'], [...]): the first view that exists (none existing is a TODO).
    def _first(m):
        names = re.findall(r"['\"]([\w.-]+)['\"]", m.group(1))
        if re.sub(r"\s*['\"][\w.-]+['\"]\s*,?", "", m.group(1)).strip():
            return bad
        for nm in names:
            if _load(nm) is not None:
                return "@include('%s'%s)" % (nm, m.group(2).rstrip())
        return bad
    html = re.sub(r"@includeFirst\(\s*\[([^\[\]]*)\]\s*((?:,\s*\[[^\[\]]*\]\s*)?)\)", _first, html)
    # @each('v', $items, 'item'[, 'empty-view' | 'raw:text']): a loop around @include.
    def _each(m):
        tail = m.group(5)
        if tail is None:
            return "@foreach(%s as $%s)@include('%s')@endforeach" % (m.group(3), m.group(4), m.group(2))
        empty = tail[4:] if tail.startswith("raw|") else "@include('%s')" % tail
        return "@forelse(%s as $%s)@include('%s')@empty%s@endforelse" % (m.group(3), m.group(4), m.group(2), empty)
    html = re.sub(r"@each\(\s*(['\"])([\w.-]+)\1\s*,\s*(\$\w+)\s*,\s*['\"](\w+)['\"]\s*(?:,\s*['\"]([^'\"]*)['\"]\s*)?\)", _each, html)
    # @includeIf('v'): included when the view exists, nothing otherwise.
    html = re.sub(r"@includeIf\(\s*(['\"])([\w.-]+)\1\s*((?:,\s*\[[^\[\]]*\]\s*)?)\)",
                  lambda m: ("@include('%s'%s)" % (m.group(2), m.group(3).rstrip())) if _load(m.group(2)) is not None else "", html)
    html = re.sub(r"@include\(\s*(['\"])([\w.-]+)\1\s*(?:,\s*\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\s*)?\)", _inc, html)
    if depth == 0:
        html = re.sub(r"@once\b(.*?)@endonce\b", _once, html, flags=re.S)
    if bad in html or (depth == 0 and re.search(r"@(?:extends|section|yield|endsection|include|push|endpush|prepend|endprepend|stack|parent|show|once|endonce|hasSection|sectionMissing|includeIf|includeWhen|includeUnless|includeFirst|each)\b", html)):
        return None
    return html


_VIEW_CALL = (r"view\(\s*('[\w.-]+')\s*(?:,\s*(\[[^\[\]$]*\])\s*)?\)"
              r"(?:\s*->\s*with\(\s*('\w+')\s*,\s*('[^'\\$]*')\s*\))?")


def _view_handlers(root: str, t: str) -> str:
    """Rewrite GET handlers that only return a view with literal data (closure, arrow function or
    controller method) into Route::view, so they share its Blade handling. Anything else is untouched."""
    def as_view(path, m):
        name, data, key, val = m.groups()
        if key:
            if data:
                return None
            data = "[%s => %s]" % (key, val)
        return "Route::view(%s, %s%s)" % (path, name, ", " + data if data else "")

    head = r"""Route::get\s*\(\s*('[^'\\{]*'|"[^"\\${]*")\s*,\s*"""

    def closure(m):
        v = re.fullmatch(_VIEW_CALL, (m.group(2) or m.group(3)).strip())
        return (v and as_view(m.group(1), v)) or m.group(0)

    def controller(m):
        body = _controller_method(root, m.group(2), m.group(3))[0]
        v = body and re.fullmatch(r"\s*return\s+" + _VIEW_CALL + r"\s*;\s*", body)
        return (v and as_view(m.group(1), v)) or m.group(0)

    t = re.sub(head + r"(?:function\s*\(\s*\)\s*\{\s*return\s+([^;{}]+);\s*\}|fn\s*\(\s*\)\s*=>\s*(view\((?:[^;])*?))\s*\)\s*(?=;)",
               closure, t)
    return re.sub(head + r"\[\s*(\w+)::class\s*,\s*'(\w+)'\s*\]\s*\)", controller, t)


def _param_views(root: str, rel: str, prefix: str) -> dict:
    """{path: translation} for `function ($id) { return view('v', ['k' => $id]); }` where the template
    uses its variables only as `{{ $k }}` and has no directives; anything richer stays a TODO."""
    p = os.path.join(root, rel)
    if not os.path.exists(p):
        return {}
    t = _strip_comments(open(p, encoding="utf-8", errors="replace").read())
    pat = (r"""Route::get\s*\(\s*(['"])([^'"]*)\1\s*,\s*(?:function\s*\(([^)]*)\)\s*\{\s*return\s+|fn\s*\(([^)]*)\)\s*=>\s*)"""
           r"""view\(\s*'([\w.-]+)'\s*,\s*\[([^\[\]]*)\]\s*\)\s*;?\s*\}?\s*\)\s*;""")
    found = {}
    for m in re.finditer(pat, t):
        args = re.findall(r"\$(\w+)", m.group(3) or m.group(4) or "")
        names = re.findall(r"\{(\w+)\}", m.group(2))
        data = {}
        for item in [x for x in m.group(6).split(",") if x.strip()]:
            kv = re.fullmatch(r"\s*'(\w+)'\s*=>\s*\$(\w+)\s*", item)
            if not kv or kv.group(2) not in args or args.index(kv.group(2)) >= len(names):
                data = None
                break
            data[kv.group(1)] = names[args.index(kv.group(2))]
        vf = os.path.join(root, "resources", "views", *m.group(5).split(".")) + ".blade.php"
        if not data or not os.path.exists(vf):
            continue
        html = re.sub(r"\{\{--.*?--\}\}", "", open(vf, encoding="utf-8").read(), flags=re.S)
        pieces = re.split(r"\{\{\s*\$(\w+)\s*\}\}", html)
        lits, used = pieces[0::2], pieces[1::2]
        if any(c in x for x in lits for c in ("{{", "{!!", "@", "<?")) or any(u not in data for u in used):
            continue
        parts = [("lit", lits[0])]
        for var, lit in zip(used, lits[1:]):
            parts += [("param_esc", data[var]), ("lit", lit)]
        path = (prefix + "/" + m.group(2).strip("/")).rstrip("/") or "/"
        found[re.sub(r"\{(\w+)\}", r":\1", path)] = ("text", parts)
    return found


def routes(root: str) -> list:
    """[(METHOD, path, params, translation-or-None, source-file)]"""
    out, names = [], {}
    for rel, prefix in (("routes/web.php", ""), ("routes/api.php", "/api")):
        p = os.path.join(root, rel)
        if not os.path.exists(p):
            continue
        t = _strip_comments(open(p, encoding="utf-8", errors="replace").read())
        t = _view_handlers(root, t)
        starts = [(m.start(), (prefix + "/" + m.group(3).strip("/")).rstrip("/") or "/") for m in _ROUTE.finditer(t)]
        for nm in re.finditer(r"->\s*name\(\s*(['\"])([\w.-]+)\1\s*\)", t):
            prev = [pth for st, pth in starts if st < nm.start()]
            if prev:
                names.setdefault(nm.group(2), prev[-1])
        for m in re.finditer(r"Route::view\s*\(\s*(['\"])(.*?)\1\s*,\s*(['\"])([\w.-]+)\3\s*(?:,\s*\[((?:[^\[\]]|\[(?:[^\[\]]|\[[^\[\]]*\])*\])*)\])?\s*\)", t, re.S):
            full = (prefix + "/" + m.group(2).strip("/")).rstrip("/") or "/"
            vf = os.path.join(root, "resources", "views", *m.group(4).split(".")) + ".blade.php"
            html = _blade_layout(root, _verbatim(open(vf, encoding="utf-8").read())) if os.path.exists(vf) else None
            if html is not None:
                # Blade comments {{-- ... --}} never reach the output.
                html = re.sub(r"\{\{--.*?--\}\}", "", html, flags=re.S)
                # @{{ ... }} is Blade's escape for a literal {{ ... }} (e.g. for JS templates).
                html = html.replace("@{{", "\x00LB\x00")
            if html is not None:
                # @for($i = A; $i <|<=|>|>=|!= B; $i++ / $i-- / $i += N / $i -= N) with integer literals: unrolled (capped at 1000).
                def _for(mm):
                    v, a, op, b = mm.group(1), int(mm.group(2)), mm.group(4), int(mm.group(5))
                    if mm.group(3) != v or mm.group(6) != v:
                        return mm.group(0)
                    st = mm.group(7)
                    if (st in ("+=", "-=")) != bool(mm.group(8)):
                        return mm.group(0)
                    d = 1 if st == "++" else -1 if st == "--" else (int(mm.group(8)) if st.startswith("+") else -int(mm.group(8)))
                    if d == 0:
                        return mm.group(0)
                    test = {"<": lambda x: x < b, "<=": lambda x: x <= b, ">": lambda x: x > b, ">=": lambda x: x >= b, "!=": lambda x: x != b}[op]
                    out, x = [], a
                    while test(x):
                        if len(out) >= 1000:
                            return mm.group(0)
                        out.append(re.sub(r"\{\{\s*\$" + v + r"\s*\}\}", str(x), mm.group(9)))
                        x += d
                    return "".join(out)
                html = re.sub(r"@for\s*\(\s*\$(\w+)\s*=\s*(-?\d+)\s*;\s*\$(\w+)\s*(<=|>=|<|>|!=)\s*(-?\d+)\s*;\s*\$(\w+)\s*(\+\+|--|\+=|-=)\s*(\d*)\s*\)(.*?)@endfor\b", _for, html, flags=re.S)
            data = {}
            if html is not None and (m.group(5) or "@php" in html or "range(" in html or "{{" in html):
                # Route::view data: literal 'key' => 'value' pairs fill {{ $key }} (HTML-escaped, as Blade does).
                import html as _h
                # 'key' => 'value' or 'key' => ['a', 'b'] (a list of literal strings, for @foreach).
                rest = (m.group(5) or "").strip().rstrip(",").strip()
                parsed = _php_array("[" + rest + "]") if rest else {}
                if isinstance(parsed, list) and not parsed:
                    parsed = {}
                if not isinstance(parsed, dict):
                    html = None
                else:
                    data.update(parsed)
                # @php($x = 'v') and @php $x = 'v'; ... @endphp with only literal string assignments set view data.
                def _php(code):
                    for st in [x.strip() for x in code.split(";") if x.strip()]:
                        q = re.fullmatch(r"\$(\w+)\s*=\s*(.+)", st, re.S)
                        if not q:
                            return None
                        # RHS: literals and already-known $vars joined by '.' (concat) or by '+'/'-' (integers).
                        if "(" in q.group(2) or ("'" not in q.group(2) and '"' not in q.group(2)):
                            r = _int_expr(q.group(2), data)
                            if r is not None:
                                data[q.group(1)] = r
                                continue
                            if "(" in q.group(2):
                                return None
                        term = r"""'[^'\\]*'|"[^"\\$]*"|-?\d+|\$\w+"""
                        toks = re.findall(r"\s*(" + term + r")\s*([.+*/%-]|$)", q.group(2))
                        if not toks or toks[-1][1] or re.sub(r"\s", "", q.group(2)) != "".join(re.sub(r"\s", "", a) + o for a, o in toks):
                            return None
                        vals = []
                        for a, _ in toks:
                            if a[0] == "$":
                                if not isinstance(data.get(a[1:]), str):
                                    return None
                                vals.append(data[a[1:]])
                            else:
                                vals.append(a[1:-1] if a[0] in "'\"" else a)
                        ops = {o for _, o in toks[:-1]}
                        if not ops:
                            r = vals[0]
                        elif ops == {"."}:
                            r = "".join(vals)
                        elif ops <= {"+", "-", "*", "/", "%"} and all(re.fullmatch(r"-?\d+", x) for x in vals):
                            # integer arithmetic with PHP precedence (* / % before + -); '/' only when exact
                            # (PHP would give a float otherwise), '%' truncates toward zero like PHP.
                            nums, sums = [int(vals[0])], []
                            for (_, o), x in zip(toks[:-1], vals[1:]):
                                x = int(x)
                                if o in "*/%":
                                    if o != "*" and x == 0:
                                        return None
                                    a = nums[-1]
                                    if o == "*":
                                        nums[-1] = a * x
                                    elif o == "/":
                                        if a % x:
                                            return None
                                        nums[-1] = a // x
                                    else:
                                        nums[-1] = abs(a) % abs(x) * (1 if a >= 0 else -1)
                                else:
                                    sums.append(o)
                                    nums.append(x)
                            r = nums[0]
                            for o, x in zip(sums, nums[1:]):
                                r = r + x if o == "+" else r - x
                            r = str(r)
                        else:
                            return None
                        # integers print as decimal text; '' and '0' are falsy, like PHP
                        data[q.group(1)] = r
                    return ""
                if html is not None:
                    # inline @php( ... ) with balanced parentheses, then @php ... @endphp blocks
                    out_h, pos = [], 0
                    for st in re.finditer(r"@php\s*\(", html):
                        if st.start() < pos:
                            continue
                        depth, j = 1, st.end()
                        while j < len(html) and depth:
                            depth += {"(": 1, ")": -1}.get(html[j], 0)
                            j += 1
                        if depth:
                            break
                        code = html[st.end():j - 1]
                        out_h.append(html[pos:st.start()] + (html[st.start():j] if _php(code) is None else ""))
                        pos = j
                    html = "".join(out_h) + html[pos:]
                    html = re.sub(r"@php\b(?!\s*\()(.*?)@endphp\b", lambda q: q.group(0) if _php(q.group(1)) is None else "", html, flags=re.S)
                    # @while($i < N) ... @php($i++) ... @endwhile with an integer $i set by @php: unrolled (capped at 1000).
                    def _while(q):
                        v, op, n, body = q.group(1), q.group(2), int(q.group(3)), q.group(4)
                        steps = re.findall(r"@php\s*\(\s*\$" + v + r"\s*(\+\+|--|\+=\s*\d+|-=\s*\d+)\s*\)", body)
                        if len(steps) != 1 or not re.fullmatch(r"-?\d+", data.get(v, "") if isinstance(data.get(v), str) else ""):
                            return q.group(0)
                        st = steps[0].replace(" ", "")
                        i, d, out = int(data[v]), (1 if st == "++" else -1 if st == "--" else int(st[2:]) * (1 if st[0] == "+" else -1)), []
                        if d == 0:
                            return q.group(0)
                        test = {"<": lambda a: a < n, "<=": lambda a: a <= n, ">": lambda a: a > n, ">=": lambda a: a >= n, "!=": lambda a: a != n}[op]
                        while test(i):
                            if len(out) >= 1000:
                                return q.group(0)
                            pre, post = re.split(r"@php\s*\(\s*\$" + v + r"\s*(?:\+\+|--|\+=\s*\d+|-=\s*\d+)\s*\)", body)
                            out.append(re.sub(r"\{\{\s*\$" + v + r"\s*\}\}", str(i), pre) + re.sub(r"\{\{\s*\$" + v + r"\s*\}\}", str(i + d), post))
                            i += d
                        data[v] = str(i)
                        return "".join(out)
                    # @while bound from view data: count($xs) / integer $n substituted first.
                    def _wh(q):
                        t = q.group(3).strip()
                        c = re.fullmatch(r"count\(\s*\$(\w+)\s*\)", t)
                        if c and isinstance(data.get(c.group(1)), (list, dict)):
                            t = str(len(data[c.group(1)]))
                        c = re.fullmatch(r"\$(\w+)", t)
                        if c and c.group(1) != q.group(1) and isinstance(data.get(c.group(1)), str) and re.fullmatch(r"-?\d+", data[c.group(1)]):
                            t = data[c.group(1)]
                        return "@while($" + q.group(1) + " " + q.group(2) + " " + t + ")"
                    html = re.sub(r"@while\s*\(\s*\$(\w+)\s*(<=|>=|<|>|!=)\s*(count\(\s*\$\w+\s*\)|\$\w+)\s*\)", _wh, html)
                    html = re.sub(r"@while\s*\(\s*\$(\w+)\s*(<=|>=|<|>|!=)\s*(-?\d+)\s*\)(.*?)@endwhile\b", _while, html, flags=re.S)
                    # @for bounds/starts from view data: count($xs) and integer $n are substituted, then unrolled as literals.
                    def _forh(q):
                        def _v(t):
                            c = re.fullmatch(r"count\(\s*\$(\w+)\s*\)", t)
                            if c and isinstance(data.get(c.group(1)), (list, dict)):
                                return str(len(data[c.group(1)]))
                            c = re.fullmatch(r"\$(\w+)", t)
                            if c and isinstance(data.get(c.group(1)), str) and re.fullmatch(r"-?\d+", data[c.group(1)]):
                                return data[c.group(1)]
                            return t
                        return "@for($" + q.group(1) + " = " + _v(q.group(2).strip()) + "; $" + q.group(3) + " " + q.group(4) + " " + _v(q.group(5).strip()) + ";" + q.group(6) + ")"
                    html = re.sub(r"@for\s*\(\s*\$(\w+)\s*=\s*([^;]+?);\s*\$(\w+)\s*(<=|>=|<|>|!=)\s*([^;]+?);([^)]*)\)", _forh, html)
                    html = re.sub(r"@for\s*\(\s*\$(\w+)\s*=\s*(-?\d+)\s*;\s*\$(\w+)\s*(<=|>=|<|>|!=)\s*(-?\d+)\s*;\s*\$(\w+)\s*(\+\+|--|\+=|-=)\s*(\d*)\s*\)(.*?)@endfor\b", _for, html, flags=re.S)
                if html is not None:
                    # @if($k) / @isset($k) ... [@else ...] @endif / @endisset with literal data: decided at convert time
                    # (PHP truthiness of a string: '' and '0' are false). Unknown keys keep the block (stays 501).
                    # @foreach($list as $v) ... @endforeach over a literal list: unrolled at convert time.
                    def _each(mm):
                        k, kk, v, body = mm.group(1), mm.group(2), mm.group(3), mm.group(4)
                        if isinstance(data.get(k), dict):
                            keys, xs = list(data[k].keys()), list(data[k].values())
                        elif isinstance(data.get(k), list):
                            keys, xs = [str(i) for i in range(len(data[k]))], data[k]
                        else:
                            return mm.group(0)
                        pre = mm.string[:mm.start()]
                        depth = len(re.findall(r"@foreach\b", pre)) - len(re.findall(r"@endforeach\b", pre)) + 1
                        def _one(i, x):
                            # nested @foreach blocks (outer-first unrolling) keep their own $loop; only $loop->parent-> is ours there.
                            segs, last, lvl, st0 = [], 0, 0, 0
                            for tm in re.finditer(r"@(end)?foreach\b", body):
                                if not tm.group(1):
                                    if lvl == 0:
                                        st0 = tm.start()
                                    lvl += 1
                                else:
                                    lvl -= 1
                                    if lvl == 0:
                                        segs.append((last, st0, tm.end()))
                                        last = tm.end()
                            if segs:
                                lp0 = {"index": str(i), "iteration": str(i + 1), "count": str(len(xs)), "remaining": str(len(xs) - i - 1), "depth": str(depth)}
                                out = []
                                for s0, s1, s2 in segs:
                                    out.append(_one_flat(i, x, body[s0:s1]))
                                    inn = re.sub(r"\{\{\s*\$loop->parent->(index|iteration|count|remaining|depth)\s*\}\}", lambda q: lp0[q.group(1)], body[s1:s2])
                                    if "$loop->parent" in inn:
                                        raise ValueError
                                    out.append(_one_flat(i, x, inn, keep_loop=True))
                                out.append(_one_flat(i, x, body[last:]))
                                return "".join(out)
                            return _one_flat(i, x, body)
                        def _one_flat(i, x, body, keep_loop=False):
                            # $loop->index/iteration/count/remaining/first/last, as Blade's $loop.
                            lp = {"index": str(i), "iteration": str(i + 1), "count": str(len(xs)), "remaining": str(len(xs) - i - 1),
                                  "first": "1" if i == 0 else "", "last": "1" if i == len(xs) - 1 else "",
                                  "odd": "1" if (i + 1) % 2 else "", "even": "" if (i + 1) % 2 else "1", "depth": str(depth)}
                            b = body if keep_loop else re.sub(r"@if\s*\(\s*(!?)\$loop->(first|last|odd|even)\s*\)(.*?)(?:@else(.*?))?@endif\b",
                                       lambda q: q.group(3) if bool(lp[q.group(2)]) != (q.group(1) == "!") else (q.group(4) or ""), body, flags=re.S)
                            if not keep_loop:
                                b = re.sub(r"\{\{\s*\$loop->(index|iteration|count|remaining|depth)\s*\}\}", lambda q: lp[q.group(1)], b)
                                # $loop->parent->X refers to the enclosing loop, which is unrolled later: hand it over as $loop->X.
                                b = b.replace("$loop->parent->", "$loop->")
                            if not isinstance(x, str):
                                # an array item: name it as hidden view data so inner loops / $v['k'] over it resolve later.
                                hid = "__fe%d" % len(data)
                                data[hid] = x
                                b = re.sub(r"\$" + v + r"(?!\w)", "$" + hid, b)
                            if kk:
                                b = re.sub(r"\{\{\s*\$" + kk + r"\s*\}\}", lambda _m: _h.escape(keys[i]), b)
                            b = re.sub(r"\{\{\s*\$" + v + r"\s*\}\}", lambda _m: _h.escape(x), b)
                            return re.sub(r"\{!!\s*\$" + v + r"\s*!!\}", lambda _m: x, b)
                        # @continue / @break, bare or with ($v == 'lit' / != / $loop->first|last|odd|even): cut the iteration there.
                        def _hit(cond, i, x):
                            if cond is None:
                                return True
                            c = re.fullmatch(r"\s*\$(\w+)\s*(===|!==|==|!=)\s*'([^'\\]*)'\s*", cond)
                            if c and c.group(1) == v and isinstance(x, str):
                                return (x == c.group(3)) == (c.group(2) in ("==", "==="))
                            c = re.fullmatch(r"\s*(!?)\$loop->(first|last|odd|even)\s*", cond)
                            if c:
                                on = {"first": i == 0, "last": i == len(xs) - 1, "odd": (i + 1) % 2 == 1, "even": (i + 1) % 2 == 0}[c.group(2)]
                                return on != (c.group(1) == "!")
                            raise ValueError
                        def _top(t):
                            # mask nested @foreach ... @endforeach blocks (same length) so only top-level directives are seen.
                            out, lvl = list(t), 0
                            pos = 0
                            for tm in re.finditer(r"@(end)?foreach\b", t):
                                if lvl:
                                    out[pos:tm.start()] = " " * (tm.start() - pos)
                                lvl += -1 if tm.group(1) else 1
                                if lvl:
                                    out[tm.start():tm.end()] = " " * (tm.end() - tm.start())
                                else:
                                    out[tm.start():tm.end()] = " " * (tm.end() - tm.start())
                                pos = tm.end()
                            return "".join(out)
                        def _strip_cb(t):
                            m = _top(t)
                            for d in reversed(list(re.finditer(r"@(continue|break)\b(?:\s*\([^()]*\))?", m))):
                                t = t[:d.start()] + t[d.end():]
                            return t
                        parts = []
                        for i, x in enumerate(xs):
                            try:
                                t = _one(i, x)
                            except ValueError:
                                return mm.group(0)
                            stop = False
                            for d in re.finditer(r"@(continue|break)\b(?:\s*\(([^()]*)\))?", _top(t)):
                                try:
                                    if not _hit(d.group(2), i, x):
                                        continue
                                except ValueError:
                                    return mm.group(0)
                                t, stop = t[:d.start()], d.group(1) == "break"
                                break
                            t = _strip_cb(t)
                            parts.append(t)
                            if stop:
                                break
                        return "".join(parts)
                    # @forelse(...) body @empty alt @endforelse: the alt when the literal list/array is empty, else a @foreach.
                    def _forelse(mm):
                        v = data.get(mm.group(2))
                        if not isinstance(v, (list, dict)):
                            return mm.group(0)
                        return mm.group(4) if not v else "@foreach(" + mm.group(1) + ")" + mm.group(3) + "@endforeach"
                    html = re.sub(r"@forelse\s*\(\s*(\$(\w+)\s+as\s+[^)]*)\)(.*?)@empty(?!\s*\()(.*?)@endforelse\b", _forelse, html, flags=re.S)
                    # @foreach(range(A, B[, step]) as $v) with integer literals: the range becomes hidden view data (capped at 1000).
                    def _rng(q):
                        a, b, st = int(q.group(1)), int(q.group(2)), int(q.group(3) or 1)
                        if st <= 0:
                            return q.group(0)
                        xs = [str(x) for x in (range(a, b + 1, st) if a <= b else range(a, b - 1, -st))]
                        if len(xs) > 1000:
                            return q.group(0)
                        hid = "__rg%d" % len(data)
                        data[hid] = xs
                        return "@foreach($" + hid + " as"
                    html = re.sub(r"@foreach\s*\(\s*range\(\s*(-?\d+)\s*,\s*(-?\d+)\s*(?:,\s*(\d+)\s*)?\)\s+as", _rng, html)
                    # Innermost loops first, so nested @foreach over separate literal arrays unrolls too.
                    while True:
                        prev = html
                        html = re.sub(r"@foreach\s*\(\s*\$(\w+)\s+as\s+(?:\$(\w+)\s*=>\s*)?\$(\w+)\s*\)((?:(?!@foreach\b).)*?)@endforeach\b", _each, html, flags=re.S)
                        if html == prev:
                            # outer loops over arrays of arrays: unroll the outermost one first (only without $loop / @continue / @break inside).
                            for hm in re.finditer(r"@foreach\s*\(\s*\$(\w+)\s+as\s+(?:\$(\w+)\s*=>\s*)?\$(\w+)\s*\)", html):
                                if not isinstance(data.get(hm.group(1)), (list, dict)):
                                    continue
                                lvl, end = 1, None
                                for tm in re.finditer(r"@(end)?foreach\b", html[hm.end():]):
                                    lvl += -1 if tm.group(1) else 1
                                    if lvl == 0:
                                        end = (hm.end() + tm.start(), hm.end() + tm.end())
                                        break
                                inner = html[hm.end():end[0]] if end else ""
                                if not end:
                                    continue
                                class _M:
                                    string = html
                                    def start(self):
                                        return hm.start()
                                    def group(self, n):
                                        return {0: html[hm.start():end[1]], 1: hm.group(1), 2: hm.group(2), 3: hm.group(3), 4: inner}[n]
                                html = html[:hm.start()] + _each(_M()) + html[end[1]:]
                                break
                            if html == prev:
                                break
                    # @switch($k) @case('v') ... @break ... @default ... @endswitch with a literal scalar: picked at convert time.
                    def _sw(mm):
                        k = mm.group(1)
                        if not isinstance(data.get(k), str) or re.search(r"@case\s*\(\s*-?\d", mm.group(2)):
                            return mm.group(0)  # numeric cases: loose comparison below
                        parts = re.split(r"""@(case\s*\(\s*(?:'([^'\\]*)'|"([^"\\$]*)")\s*\)|default)""", mm.group(2))
                        cases = [(parts[i + 1] if parts[i + 1] is not None else parts[i + 2], parts[i + 3])
                                 for i in range(1, len(parts) - 3, 4)]
                        hit = next((i for i, (lab, _) in enumerate(cases) if lab == data[k]), None)
                        if hit is None:
                            hit = next((i for i, (lab, _) in enumerate(cases) if lab is None), None)
                        if hit is None:
                            return ""
                        out = ""
                        for _, body in cases[hit:]:  # fall through until @break, as PHP does
                            if "@break" in body:
                                return out + body.split("@break", 1)[0]
                            out += body
                        return out
                    html = re.sub(r"@switch\s*\(\s*\$(\w+)\s*\)(.*?)@endswitch\b", _sw, html, flags=re.S)
                    def _blk(mm):
                        k = mm.group(2)
                        if mm.group(1) in ("if", "unless") and k not in data:
                            return mm.group(0)
                        t0 = mm.group(0)
                        if "@elseif" in t0:
                            if mm.group(1) != "if" or not re.fullmatch(r"(?:(?!@if\b).)*", t0[3:], re.S):
                                return t0
                            ok = bool(data[k]) if isinstance(data[k], list) else data[k] not in ("", "0")
                            pos = t0.index("@elseif")
                            return mm.group(3).split("@elseif", 1)[0] if ok else "@" + t0[pos + len("@else"):]
                        ok = (k in data) if mm.group(1) == "isset" else (bool(data[k]) if isinstance(data[k], list) else data[k] not in ("", "0"))
                        if mm.group(1) == "unless":
                            ok = not ok
                        return mm.group(3) if ok else (mm.group(4) or "")
                    html = re.sub(r"@(if|isset|unless)\s*\(\s*\$(\w+)\s*\)(.*?)(?:@else(.*?))?@end(?:if|isset|unless)\b", _blk, html, flags=re.S)
                    html = re.sub(r"\{\{\s*\$(\w+)\s*\}\}", lambda mm: _h.escape(data[mm.group(1)]) if isinstance(data.get(mm.group(1)), str) else mm.group(0), html)
                    # {!! $key !!} prints the value unescaped, as Blade does.
                    html = re.sub(r"\{!!\s*\$(\w+)\s*!!\}", lambda mm: data[mm.group(1)] if isinstance(data.get(mm.group(1)), str) else mm.group(0), html)
            if html is not None:
                # {{ $k ?? 'default' }}: the literal value when given (escaped), else the default (escaped), as Blade does.
                import html as _h2
                _d = data
                html = re.sub(r"""\{\{\s*\$(\w+)\s*\?\?\s*(?:'([^'\\]*)'|"([^"\\$]*)")\s*\}\}""",
                              lambda q: _h2.escape(_d[q.group(1)] if isinstance(_d.get(q.group(1)), str)
                                                   else (q.group(2) if q.group(2) is not None else q.group(3))), html)
                # {{ $k ? 'a' : 'b' }} and {{ $k ?: 'b' }} over known data, with PHP truthiness ("" and "0" and [] are false).
                def _tern(q):
                    v = _d.get(q.group(1))
                    if v is None:
                        return q.group(0)
                    truthy = bool(v) and v != "0"
                    if q.group(2) is None:
                        if not truthy:
                            return _h2.escape(q.group(4))
                        return _h2.escape(v) if isinstance(v, str) else q.group(0)
                    return _h2.escape(q.group(2) if truthy else q.group(4))
                html = re.sub(r"""\{\{\s*\$(\w+)\s*\?\s*(?:'([^'\\]*)'\s*)?:\s*('([^'\\]*)')\s*\}\}""", _tern, html)
                # {{ $list[N] }} (escaped) and {!! $list[N] !!} for literal lists; a missing index stays a TODO.
                def _idx(q, esc):
                    v = _d.get(q.group(1))
                    i = int(q.group(2))
                    if not isinstance(v, list) or not (0 <= i < len(v)) or not isinstance(v[i], str):
                        return q.group(0)
                    return _h2.escape(v[i]) if esc else v[i]
                def _key(q, esc):
                    v = _d.get(q.group(1))
                    if not isinstance(v, dict) or not isinstance(v.get(q.group(2)), str):
                        return q.group(0)
                    return _h2.escape(v[q.group(2)]) if esc else v[q.group(2)]
                html = re.sub(r"\{\{\s*\$(\w+)\[\s*'(\w+)'\s*\]\s*\}\}", lambda q: _key(q, True), html)
                html = re.sub(r"\{!!\s*\$(\w+)\[\s*'(\w+)'\s*\]\s*!!\}", lambda q: _key(q, False), html)
                html = re.sub(r"\{\{\s*\$(\w+)\[\s*(\d+)\s*\]\s*\}\}", lambda q: _idx(q, True), html)
                html = re.sub(r"\{!!\s*\$(\w+)\[\s*(\d+)\s*\]\s*!!\}", lambda q: _idx(q, False), html)
                # {{ $k OP 'lit' ? 'a' : 'b' }} with == != === !== < > <= >= (PHP 8 string comparison: numeric strings compare as numbers).
                def _cmpt(q):
                    v, op, lit = _d.get(q.group(1)), q.group(2), (q.group(3) if q.group(3) is not None else q.group(4))
                    if not isinstance(v, str):
                        return q.group(0)
                    num = r"\s*[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\s*"
                    if op in ("===", "!=="):
                        c = 0 if (v == lit and q.group(4) is None) else 1
                    elif q.group(4) is not None and not re.fullmatch(num, v):
                        return q.group(0)
                    elif re.fullmatch(num, v) and re.fullmatch(num, lit):
                        a, b = float(v), float(lit)
                        c = (a > b) - (a < b)
                    else:
                        c = (v > lit) - (v < lit) if op not in ("==", "!=") else (0 if v == lit else 1)
                    ok = {"==": c == 0, "===": c == 0, "!=": c != 0, "!==": c != 0, "<": c < 0, ">": c > 0, "<=": c <= 0, ">=": c >= 0}[op]
                    return _h2.escape(q.group(5) if ok else q.group(6))
                html = re.sub(r"""\{\{\s*\$(\w+)\s*(===|!==|==|!=|<=|>=|<|>)\s*(?:'([^'\\]*)'|(-?\d+(?:\.\d+)?))\s*\?\s*'([^'\\]*)'\s*:\s*'([^'\\]*)'\s*\}\}""", _cmpt, html)
            if html is not None:
                # {{ fn($k) }} for a few pure PHP string functions over literal data (escaped); count() for lists.
                _fns = {"strtoupper": str.upper, "strtolower": str.lower, "ucfirst": lambda x: x[:1].upper() + x[1:],
                        "lcfirst": lambda x: x[:1].lower() + x[1:], "ucwords": lambda x: re.sub(r"(^|\s)(\S)", lambda q: q.group(1) + q.group(2).upper(), x),
                        "trim": lambda x: x.strip(" \t\n\r\0\x0b"), "strlen": lambda x: str(len(x.encode("utf-8"))),
                        "strrev": lambda x: x[::-1], "nl2br": lambda x: x}
                def _num(op):
                    def g(x):
                        import math, decimal
                        if not re.fullmatch(r"-?\d+(?:\.\d+)?", x):
                            raise ValueError
                        v = float(x) if "." in x else int(x)
                        if op == "abs":
                            r = abs(v)
                        elif op == "intval":
                            r = int(v)
                        elif op == "floor":
                            r = float(math.floor(v))
                        elif op == "ceil":
                            r = float(math.ceil(v))
                        else:
                            r = float(decimal.Decimal(x).quantize(decimal.Decimal(1), rounding=decimal.ROUND_HALF_UP))
                        return str(r) if isinstance(r, int) else format(r, ".14g")
                    return g
                for _op in ("abs", "intval", "floor", "ceil", "round"):
                    _fns[_op] = _num(_op)
                # multi-argument calls over literals and known $vars: str_repeat, substr (ASCII), str_replace, implode, number_format(int)
                def _fnargs(q):
                    f, raw = q.group(1), q.group(2)
                    args = []
                    for a in re.findall(r"""\s*('[^'\\]*'|"[^"\\$]*"|-?\d+|\$\w+)\s*(?:,|$)""", raw):
                        args.append(data.get(a[1:]) if a[0] == "$" else (a[1:-1] if a[0] in "'\"" else int(a)))
                    if ",".join(re.sub(r"\s", "", x) for x in re.findall(r"""'[^'\\]*'|"[^"\\$]*"|-?\d+|\$\w+""", raw)) != re.sub(r"\s", "", raw) or None in args:
                        return q.group(0)
                    try:
                        if f == "str_repeat" and len(args) == 2 and isinstance(args[0], str) and isinstance(args[1], int) and 0 <= args[1] <= 1000:
                            r = args[0] * args[1]
                        elif f == "substr" and len(args) in (2, 3) and isinstance(args[0], str) and args[0].isascii() and all(isinstance(x, int) for x in args[1:]):
                            s0, st = args[0], args[1]
                            st = max(len(s0) + st, 0) if st < 0 else st
                            if st > len(s0):
                                r = ""
                            elif len(args) == 2:
                                r = s0[st:]
                            else:
                                ln = args[2]
                                r = s0[st:st + ln] if ln >= 0 else s0[st:len(s0) + ln]
                        elif f == "str_replace" and len(args) == 3 and all(isinstance(x, str) for x in args) and args[0]:
                            r = args[2].replace(args[0], args[1])
                        elif f == "implode" and len(args) == 2 and isinstance(args[0], str) and isinstance(args[1], list):
                            r = args[0].join(args[1])
                        elif f == "round" and len(args) == 2 and isinstance(args[0], str) and re.fullmatch(r"-?\d+(?:\.\d+)?", args[0]) and isinstance(args[1], int) and 0 <= args[1] <= 10:
                            import decimal
                            d = decimal.Decimal(args[0]).quantize(decimal.Decimal(1).scaleb(-args[1]), rounding=decimal.ROUND_HALF_UP)
                            r = format(float(d), ".14g")
                        elif f == "number_format" and len(args) in (1, 2, 3, 4) and all(isinstance(x, str) for x in args[2:]) and isinstance(args[0], str) and re.fullmatch(r"-?\d+(?:\.\d+)?", args[0]) and (len(args) == 1 or (isinstance(args[1], int) and 0 <= args[1] <= 10)):
                            import decimal
                            nd = args[1] if len(args) >= 2 else 0
                            d = decimal.Decimal(args[0]).quantize(decimal.Decimal(1).scaleb(-nd), rounding=decimal.ROUND_HALF_UP)
                            r = f"{d:,.{nd}f}"
                            if r.startswith("-") and not d:
                                r = r[1:]
                            if len(args) > 2:
                                dp, ts = args[2], args[3] if len(args) == 4 else ","
                                r = r.replace(",", "\x02").replace(".", dp).replace("\x02", ts)
                        else:
                            return q.group(0)
                    except Exception:
                        return q.group(0)
                    return _h2.escape(r)
                html = re.sub(r"\{\{\s*(\w+)\s*\(([^(){}]*,[^(){}]*|\s*(?:\$\w+|'[^'\\]*'|-?\d+)\s*)\)\s*\}\}", _fnargs, html)
                class _FnM:
                    # regroup: 1 = calls, 2 = var, 3 = closing parens, 4 = lookups (kept stable for _fn)
                    def __init__(self, m):
                        self.m = m
                    def group(self, i):
                        return self.m.group({0: 0, 1: 1, 2: 2, 3: 4, 4: 3}[i])
                def _fn(q):
                    # nested calls apply innermost first: {{ ucfirst(trim($k)) }}
                    fs = re.findall(r"(\w+)\s*\(", q.group(1))
                    if len(fs) != q.group(3).count(")"):
                        return q.group(0)
                    val = data.get(q.group(2))
                    # optional lookups: {{ strrev(strtoupper(trim($u['name']))) }}
                    for key in re.findall(r"\[(?:'([\w-]*)'|(\d+))\]", q.group(4) or ""):
                        if key[1] and isinstance(val, list) and int(key[1]) < len(val):
                            val = val[int(key[1])]
                        elif key[0] and isinstance(val, dict) and key[0] in val:
                            val = val[key[0]]
                        else:
                            return q.group(0)
                    for f in reversed(fs):
                        if f == "count" and isinstance(val, list):
                            val = str(len(val))
                        elif f in _fns and f != "nl2br" and isinstance(val, str) and (val.isascii() or f in ("strlen", "trim")):
                            try:
                                val = _fns[f](val)
                            except ValueError:
                                return q.group(0)
                        else:
                            return q.group(0)
                    if not isinstance(val, str):
                        return q.group(0)
                    return _h2.escape(val)
                html = re.sub(r"\{\{\s*((?:\w+\s*\(\s*)+)\$(\w+)((?:\[(?:'[\w-]*'|\d+)\])*)\s*((?:\)\s*)+)\}\}", lambda q: _fn(_FnM(q)), html)
                # one-argument string functions over a literal or an item ($xs[0] / $u['k']): {{ strlen('abc') }}, {{ strtoupper($xs[0]) }}
                def _fn1(q):
                    f, arg = q.group(1), q.group(2).strip()
                    lq = re.fullmatch(r"'([^'\\]*)'", arg)
                    if lq:
                        val = lq.group(1)
                    else:
                        it = re.fullmatch(r"\$(\w+)\s*\[\s*(?:(\d+)|'(\w+)')\s*\]", arg)
                        if not it:
                            return q.group(0)
                        base = data.get(it.group(1))
                        try:
                            val = base[int(it.group(2))] if it.group(2) is not None else base[it.group(3)]
                        except (TypeError, KeyError, IndexError):
                            return q.group(0)
                    if f not in _fns or f == "nl2br" or not isinstance(val, str) or not (val.isascii() or f in ("strlen", "trim")):
                        return q.group(0)
                    try:
                        return _h2.escape(_fns[f](val))
                    except ValueError:
                        return q.group(0)
                html = re.sub(r"\{\{\s*(\w+)\s*\(\s*('[^'\\]*'|\$\w+\s*\[[^\]]*\])\s*\)\s*\}\}", _fn1, html)
                # array helpers over literal data: max/min (numbers), end/reset (last/first), array_sum, in_array(...) ? 'a' : 'b'.
                def _arg(t):
                    t = t.strip()
                    m1 = re.fullmatch(r"'([^'\\]*)'", t)
                    if m1:
                        return m1.group(1)
                    if re.fullmatch(r"-?\d+(?:\.\d+)?", t):
                        return t
                    m1 = re.fullmatch(r"\$(\w+)\s*\[\s*(?:(\d+)|'(\w+)')\s*\]", t)
                    if m1:
                        base = data.get(m1.group(1))
                        try:
                            return base[int(m1.group(2))] if m1.group(2) is not None else base[m1.group(3)]
                        except (TypeError, KeyError, IndexError):
                            return None
                    m1 = re.fullmatch(r"\$(\w+)", t)
                    if m1 and m1.group(1) in data:
                        return data[m1.group(1)]
                    m1 = re.fullmatch(r"\[(.*)\]", t, re.S)
                    if m1:
                        items = [_arg(x) for x in m1.group(1).split(",")] if m1.group(1).strip() else []
                        return items if all(isinstance(x, str) for x in items) else None
                    return None
                def _nums(xs):
                    if not xs or not all(isinstance(x, str) and re.fullmatch(r"-?\d+(?:\.\d+)?", x) for x in xs):
                        return None
                    return [float(x) if "." in x else int(x) for x in xs]
                def _fmt(v):
                    return str(v) if isinstance(v, int) else format(v, ".14g")
                def _arrfn(q):
                    f, raw = q.group(1), q.group(2)
                    args = [_arg(x) for x in re.split(r",(?![^\[]*\])", raw)] if raw.strip() else []
                    if any(a is None for a in args):
                        return q.group(0)
                    if f in ("max", "min"):
                        xs = args[0] if len(args) == 1 and isinstance(args[0], list) else args
                        ns = _nums(xs)
                        if ns is None:
                            return q.group(0)
                        return _fmt(max(ns) if f == "max" else min(ns))
                    if f in ("end", "reset") and len(args) == 1 and isinstance(args[0], list) and args[0] and isinstance(args[0][-1 if f == "end" else 0], str):
                        return _h2.escape(args[0][-1 if f == "end" else 0])
                    if f == "array_sum" and len(args) == 1 and isinstance(args[0], list):
                        ns = _nums(args[0]) if args[0] else [0]
                        return q.group(0) if ns is None else _fmt(sum(ns))
                    return q.group(0)
                html = re.sub(r"\{\{\s*(max|min|end|reset|array_sum)\s*\(((?:[^(){}\[\]]|\[[^\[\]]*\])*)\)\s*\}\}", _arrfn, html)
                def _inarr(q):
                    xs = data.get(q.group(2))
                    if not isinstance(xs, list):
                        return q.group(0)
                    return _h2.escape(q.group(3) if q.group(1) in xs else q.group(4))
                html = re.sub(r"\{\{\s*in_array\(\s*'([^'\\]*)'\s*,\s*\$(\w+)\s*\)\s*\?\s*'([^'\\]*)'\s*:\s*'([^'\\]*)'\s*\}\}", _inarr, html)
                # str_pad / sprintf over literals and known $vars (ASCII): {{ str_pad($n, 3, '0', STR_PAD_LEFT) }}, {{ sprintf('%03d', $n) }}.
                def _fmtfn(q):
                    f, raw = q.group(1), q.group(2)
                    parts = [x.strip() for x in re.split(r",(?=(?:[^'\x22]*['\x22][^'\x22]*['\x22])*[^'\x22]*$)", raw)]
                    if f == "str_pad":
                        if not 2 <= len(parts) <= 4:
                            return q.group(0)
                        sv, ln = _arg(parts[0]), _arg(parts[1])
                        pad = _arg(parts[2]) if len(parts) > 2 else " "
                        mode = parts[3] if len(parts) > 3 else "STR_PAD_RIGHT"
                        if not (isinstance(sv, str) and isinstance(ln, str) and isinstance(pad, str) and pad and re.fullmatch(r"\d+", ln) and int(ln) <= 1000 and sv.isascii() and pad.isascii()):
                            return q.group(0)
                        n = int(ln) - len(sv)
                        if n <= 0:
                            return _h2.escape(sv)
                        if mode == "STR_PAD_LEFT":
                            return _h2.escape((pad * n)[:n] + sv)
                        if mode == "STR_PAD_RIGHT":
                            return _h2.escape(sv + (pad * n)[:n])
                        if mode == "STR_PAD_BOTH":
                            l = n // 2
                            return _h2.escape((pad * l)[:l] + sv + (pad * (n - l))[:n - l])
                        return q.group(0)
                    fm = re.fullmatch(r"('|\x22)(.*)\1", parts[0], re.S) if parts else None
                    if not fm:
                        return q.group(0)
                    vals = [_arg(x) for x in parts[1:]]
                    if any(not isinstance(v, str) for v in vals):
                        return q.group(0)
                    it = iter(vals)
                    def _one(sp):
                        if sp.group(0) == "%%":
                            return "%"
                        v = next(it, None)
                        if v is None:
                            raise ValueError
                        flag, width, prec, conv = sp.group(1), sp.group(2), sp.group(3), sp.group(4)
                        if conv in "df":
                            if not re.fullmatch(r"-?\d+(?:\.\d+)?", v):
                                raise ValueError
                            body = str(int(float(v))) if conv == "d" else format(float(v), "." + (prec or "6") + "f")
                        else:
                            body = v[:int(prec)] if prec else v
                        w = int(width or 0)
                        if flag == "-":
                            return body.ljust(w)
                        if flag == "0" and conv in "df":
                            neg = body.startswith("-")
                            return ("-" if neg else "") + body.lstrip("-").rjust(w - neg, "0")
                        return body.rjust(w)
                    try:
                        out = re.sub(r"%%|%([-0]?)(\d*)(?:\.(\d+))?([dfs])", _one, fm.group(2))
                    except ValueError:
                        return q.group(0)
                    if next(it, None) is not None or "%" in re.sub(r"%%|%[-0]?\d*(?:\.\d+)?[dfs]", "", fm.group(2)):
                        return q.group(0)
                    return _h2.escape(out)
                html = re.sub(r"\{\{\s*(str_pad|sprintf)\s*\(([^(){}]*)\)\s*\}\}", _fmtfn, html)
                # {{ a . b . c }}: concatenation of literals, known $vars, items and one-arg string functions over them.
                def _cat(q):
                    parts = re.split(r"\.(?=(?:[^']*'[^']*')*[^']*$)", q.group(1))
                    if len(parts) < 2:
                        return q.group(0)
                    out = []
                    for t in parts:
                        t = t.strip()
                        fm = re.fullmatch(r"(\w+)\s*\((.*)\)", t)
                        if fm and fm.group(1) in _fns and fm.group(1) != "nl2br":
                            v = _arg(fm.group(2))
                            if not isinstance(v, str) or not (v.isascii() or fm.group(1) in ("strlen", "trim")):
                                return q.group(0)
                            try:
                                v = _fns[fm.group(1)](v)
                            except ValueError:
                                return q.group(0)
                        else:
                            v = _arg(t)
                        if not isinstance(v, str):
                            return q.group(0)
                        out.append(v)
                    return _h2.escape("".join(out))
                html = re.sub(r"\{\{\s*((?:[^{}']|'[^'\\]*')+?\.(?:[^{}']|'[^'\\]*')+?)\s*\}\}", _cat, html)
                # items inside arithmetic: {{ $u['age'] + 1 }}, {{ $ns[0] * $ns[1] }} (numeric items substituted first).
                def _itemarith(q):
                    def _sub(m):
                        v = _arg(m.group(0))
                        if not isinstance(v, str) or not re.fullmatch(r"-?\d+(?:\.\d+)?", v):
                            raise ValueError
                        return "(" + v + ")"
                    try:
                        e = re.sub(r"\$\w+\s*\[[^\]]*\]", _sub, q.group(1))
                    except ValueError:
                        return q.group(0)
                    r = _int_expr(e, data)
                    return q.group(0) if r is None else _h2.escape(str(r))
                html = re.sub(r"\{\{\s*((?=[^{}]*\$\w+\s*\[)(?=[^{}]*[-+*/%])[\w$\s+\-*/%().\[\]']+?)\s*\}\}", _itemarith, html)
                # {{ L op R ? 'a' : 'b' }} where L/R are numbers from count(), items or arithmetic (PHP 8 numeric comparison).
                def _val(t):
                    t = t.strip()
                    c = re.fullmatch(r"count\(\s*\$(\w+)\s*\)", t)
                    if c:
                        v = data.get(c.group(1))
                        return str(len(v)) if isinstance(v, (list, dict)) else None
                    v = _arg(t)
                    if isinstance(v, str):
                        return v
                    try:
                        e = re.sub(r"\$\w+\s*\[[^\]]*\]", lambda m: "(" + _arg(m.group(0)) + ")", t)
                    except TypeError:
                        return None
                    r = _int_expr(e, data)
                    return None if r is None else str(r)
                def _ctern(q):
                    l, op, r = _val(q.group(1)), q.group(2), _val(q.group(3))
                    num = re.compile(r"-?\d+(?:\.\d+)?")
                    if l is None or r is None:
                        return q.group(0)
                    if num.fullmatch(l) and num.fullmatch(r):
                        a, b = float(l), float(r)
                        c = (a > b) - (a < b)
                    elif op in ("===", "!==", "==", "!="):
                        c = 0 if l == r else 1
                    else:
                        return q.group(0)
                    ok = {"==": c == 0, "===": c == 0 and (num.fullmatch(l) is None) == (num.fullmatch(r) is None), "!=": c != 0, "!==": c != 0, "<": c < 0, ">": c > 0, "<=": c <= 0, ">=": c >= 0}[op]
                    return _h2.escape(q.group(4) if ok else q.group(5))
                html = re.sub(r"\{\{\s*((?:[^{}?']|\[\s*'\w+'\s*\])+?)\s*(===|!==|==|!=|<=|>=|<|>)\s*((?:[^{}?']|\[\s*'\w+'\s*\])+?)\s*\?\s*'([^'\\]*)'\s*:\s*'([^'\\]*)'\s*\}\}", _ctern, html)
                # @if(L op R) ... [@else ...] @endif with the same comparisons as the ternary (no nested @if in the body).
                def _cmp(ls, op, rs):
                    l, r = _val(ls), _val(rs)
                    num = re.compile(r"-?\d+(?:\.\d+)?")
                    if l is None or r is None:
                        return None
                    if num.fullmatch(l) and num.fullmatch(r):
                        a, b = float(l), float(r)
                        c = (a > b) - (a < b)
                    elif op in ("===", "!==", "==", "!="):
                        c = 0 if l == r else 1
                    else:
                        return None
                    return {"==": c == 0, "===": c == 0 and (num.fullmatch(l) is None) == (num.fullmatch(r) is None), "!=": c != 0, "!==": c != 0, "<": c < 0, ">": c > 0, "<=": c <= 0, ">=": c >= 0}[op]
                def _cif(q):
                    ok = _cmp(q.group(1), q.group(2), q.group(3))
                    if ok is None:
                        return q.group(0)
                    return q.group(4) if ok else (q.group(5) or "")
                # @if(...) ... @elseif(...) ... [@else ...] @endif (no nested @if): rewritten as nested @if/@else so the comparison loop below resolves it.
                def _elif(q):
                    n = len(re.findall(r"@elseif\b", q.group(0)))
                    return re.sub(r"@elseif\b", "@else@if", q.group(0)[:-len("@endif")]) + "@endif" * (n + 1)
                html = re.sub(r"@if\b(?:(?!@if\b|@endif\b).)*?@elseif\b(?:(?!@if\b|@endif\b).)*?@endif\b", _elif, html, flags=re.S)
                # plain @if($k) left over (e.g. from @elseif($k)): PHP truthiness of literal data, as a comparison the loop below resolves.
                def _ptruth(q):
                    v = data.get(q.group(1))
                    if isinstance(v, (list, dict)):
                        return "@if(1 == " + ("1" if v else "0") + ")"
                    if isinstance(v, str):
                        return "@if(1 == " + ("0" if v in ("", "0") else "1") + ")"
                    return q.group(0)
                html = re.sub(r"@if\s*\(\s*\$(\w+)\s*\)", _ptruth, html)
                # @json($k) over literal view data: json_encode($v, 15) (HEX_TAG|AMP|APOS|QUOT, escaped slashes).
                def _jsond(q):
                    if q.group(1) not in data:
                        return q.group(0)
                    j = json.dumps(data[q.group(1)], separators=(",", ":"), ensure_ascii=True)
                    for a, b in (("\\" + '"', "\\u0022"), ("/", "\\/"), ("<", "\\u003C"), (">", "\\u003E"), ("&", "\\u0026"), ("'", "\\u0027")):
                        j = j.replace(a, b)
                    return j
                html = re.sub(r"@json\(\s*\$(\w+)\s*\)", _jsond, html)
                # @checked($k) / @selected($k) / @disabled($k) / @readonly($k) / @required($k) over literal data: the attribute word when truthy.
                def _attrd(q):
                    if q.group(2) not in data:
                        return q.group(0)
                    v = data[q.group(2)]
                    t = bool(v) if isinstance(v, (list, dict)) else (isinstance(v, str) and v not in ("", "0"))
                    return q.group(1) if t else ""
                html = re.sub(r"@(checked|selected|disabled|readonly|required)\(\s*\$(\w+)\s*\)", _attrd, html)
                def _attrc(q):
                    ok = _cmp(q.group(2), q.group(3), q.group(4))
                    if ok is None:
                        return q.group(0)
                    return q.group(1) if ok else ""
                html = re.sub(r"@(checked|selected|disabled|readonly|required)\(\s*((?:[^(){}?'@]|\[\s*'\w+'\s*\])+?)\s*(===|!==|==|!=|<=|>=|<|>)\s*((?:[^(){}?'@]|'[^'\\]*'|\[\s*'\w+'\s*\])+?)\s*\)", _attrc, html)
                # @switch($k) @case('a') ... @break ... @default ... @endswitch over literal data (no nested @switch).
                def _sw(q):
                    v = data.get(q.group(1))
                    if isinstance(v, bool) or not isinstance(v, (str, int)):
                        return q.group(0)
                    v = str(v)
                    def _same(a, b):
                        # PHP 8 loose ==: numeric strings compare as numbers, others as strings.
                        nr = re.compile(r"\s*-?\d+(?:\.\d+)?\s*")
                        if nr.fullmatch(a) and nr.fullmatch(b):
                            return float(a) == float(b)
                        return a == b
                    parts = re.split(r"(@case\(\s*(?:'[^'\\]*'|-?\d+)\s*\)|@default\b)", q.group(2))
                    out, hit = None, False
                    for i in range(1, len(parts), 2):
                        lab = parts[i]
                        body = parts[i + 1]
                        if lab.startswith("@case"):
                            c = re.search(r"\((.*)\)", lab).group(1).strip()
                            c = c[1:-1] if c.startswith("'") else c
                            hit = hit or _same(c, v)
                        else:
                            hit = True
                        if hit:
                            out = (out or "") + re.split(r"@break\b", body)[0]
                            if re.search(r"@break\b", body):
                                break
                    return out or ""
                html = re.sub(r"@switch\(\s*\$(\w+)\s*\)((?:(?!@switch\b).)*?)@endswitch\b", _sw, html, flags=re.S)
                # @class(['a', 'b' => $k, 'c' => true]) / @style([...]) over literal data: Arr::toCssClasses / toCssStyles.
                def _cls(q):
                    out = []
                    for e in [x.strip() for x in q.group(2).split(",") if x.strip()]:
                        m = re.fullmatch(r"'([^'\\]*)'(?:\s*=>\s*(?:\$(\w+)|(true|false)))?", e)
                        if not m:
                            cm = re.fullmatch(r"'([^'\\]*)'\s*=>\s*(.+?)\s*(===|!==|==|!=|<=|>=|<|>)\s*(.+)", e)
                            ok = _cmp(cm.group(2), cm.group(3), cm.group(4)) if cm else None
                            if ok is None:
                                return q.group(0)
                            if ok:
                                out.append(cm.group(1).rstrip(";") if q.group(1) == "style" else cm.group(1))
                            continue
                        if m.group(2):
                            if m.group(2) not in data:
                                return q.group(0)
                            v = data[m.group(2)]
                            on = bool(v) if isinstance(v, (list, dict)) else (isinstance(v, str) and v not in ("", "0"))
                        else:
                            on = m.group(3) != "false"
                        if on:
                            out.append(m.group(1).rstrip(";") if q.group(1) == "style" else m.group(1))
                    if q.group(1) == "style":
                        return 'style="%s"' % " ".join(x + ";" for x in out)
                    return 'class="%s"' % " ".join(out)
                html = re.sub(r"@(class|style)\(\s*\[([^\]]*)\]\s*\)", _cls, html)
                # {{ __('k') }} / @lang('k') / {{ trans('k') }}: lang/<locale>.json or lang/<locale>/<file>.php (literal
                # arrays) at convert time; locale from config/app.php, default "en"; unknown keys print the key (Laravel).
                def _tr(key):
                    loc = "en"
                    cf = os.path.join(root, "config", "app.php")
                    if os.path.exists(cf):
                        mm = re.search(r"['\"]locale['\"]\s*=>\s*(?:env\(\s*['\"]APP_LOCALE['\"]\s*,\s*)?['\"]([\w-]+)['\"]", open(cf, encoding="utf-8").read())
                        if mm:
                            loc = mm.group(1)
                    for base in (os.path.join(root, "lang"), os.path.join(root, "resources", "lang")):
                        jf = os.path.join(base, loc + ".json")
                        if os.path.exists(jf):
                            try:
                                d = json.load(open(jf, encoding="utf-8"))
                                if key in d:
                                    return d[key]
                            except ValueError:
                                pass
                        if "." in key:
                            fn, k2 = key.split(".", 1)
                            pf = os.path.join(base, loc, fn + ".php")
                            if os.path.exists(pf):
                                mm = re.search(r"['\"]" + re.escape(k2) + r"['\"]\s*=>\s*'((?:[^'\\]|\\.)*)'", open(pf, encoding="utf-8").read())
                                if mm:
                                    return mm.group(1).replace("\\'", "'")
                    return key
                def _trr(q):
                    # optional literal replacements: __('k', ['name' => 'Taro']) -> :name, :Name, :NAME (Laravel)
                    t = _tr(q.group(2))
                    if q.group(3) is not None:
                        pairs = []
                        for a, k, _b, lit, var in re.findall(r"""(['"])(\w+)\1\s*=>\s*(?:(['"])((?:(?!\3).)*)\3|\$(\w+))""", q.group(3)):
                            if var:
                                lit = data.get(var)
                                if isinstance(lit, bool) or not isinstance(lit, (str, int, float)):
                                    return None
                                lit = str(lit)
                            pairs.append((a, k, _b, lit))
                        if len(pairs) != len([x for x in q.group(3).split(",") if x.strip()]):
                            return None
                        for _a, k, _b, v in sorted(pairs, key=lambda z: -len(z[1])):
                            t = t.replace(":" + k.upper(), v.upper()).replace(":" + k[:1].upper() + k[1:], v[:1].upper() + v[1:]).replace(":" + k, v)
                    return t
                _TRA = r"""(['"])([^'"]+)\1\s*(?:,\s*\[([^\]]*)\]\s*)?\)"""
                def _trsub(pat, esc):
                    def f(q):
                        t = _trr(q)
                        return q.group(0) if t is None else (_html_esc(t) if esc else t)
                    return lambda h: re.sub(pat, f, h)
                html = _trsub(r"\{\{\s*(?:__|trans)\(\s*" + _TRA + r"\s*\}\}", True)(html)
                html = _trsub(r"\{!!\s*(?:__|trans)\(\s*" + _TRA + r"\s*!!\}", False)(html)
                html = _trsub(r"@lang\(\s*" + _TRA, True)(html)
                # trans_choice('k', 3) / @choice('k', 3) with a literal count: {0} / [1,4] / [5,*] segments,
                # otherwise "one|many" (count == 1 -> first); :count is filled (Laravel's MessageSelector).
                def _choice(q):
                    cv = q.group(3)
                    if cv.startswith("$"):
                        cv = data.get(cv[1:])
                        if isinstance(cv, bool) or not isinstance(cv, (int, str)) or not str(cv).lstrip("-").isdigit():
                            return None
                    t, c = _tr(q.group(2)), int(cv)
                    segs = t.split("|")
                    pick = None
                    for sg in segs:
                        mm = re.match(r"\s*\{(\d+)\}\s*(.*)$", sg, re.S)
                        if mm and int(mm.group(1)) == c:
                            pick = mm.group(2); break
                        mm = re.match(r"\s*\[(\d+|\*)\s*,\s*(\d+|\*)\]\s*(.*)$", sg, re.S)
                        if mm and (mm.group(1) == "*" or c >= int(mm.group(1))) and (mm.group(2) == "*" or c <= int(mm.group(2))):
                            pick = mm.group(3); break
                    if pick is None:
                        plain = [re.sub(r"^\s*(\{\d+\}|\[[^\]]*\])\s*", "", x) for x in segs]
                        pick = plain[0] if (c == 1 or len(plain) == 1) else plain[1]
                    return pick.replace(":count", str(c))
                html = re.sub(r"\{\{\s*trans_choice\(\s*(['\"])([^'\"]+)\1\s*,\s*(\d+|\$\w+)\s*\)\s*\}\}", lambda q: q.group(0) if _choice(q) is None else _html_esc(_choice(q)), html)
                html = re.sub(r"@choice\(\s*(['\"])([^'\"]+)\1\s*,\s*(\d+|\$\w+)\s*\)", lambda q: q.group(0) if _choice(q) is None else _html_esc(_choice(q)), html)
                # {{ config('file.key', 'default') }}: a literal string/number in config/<file>.php at convert time;
                # values computed by env() or code are left untouched (they need the runtime environment).
                def _cfg(q):
                    fn, _, key = q.group(2).partition(".")
                    cf = os.path.join(root, "config", fn + ".php")
                    if key and os.path.exists(cf):
                        src = open(cf, encoding="utf-8").read()
                        # nested keys (a.b.c): narrow src to the balanced [ ... ] of each parent key
                        *parents, key = key.split(".")
                        def _top(x):
                            # same length; text inside nested [ ... ] (outside quotes) blanked, so keys match at this level only
                            out, d, qch, bs = [], 0, None, False
                            for ch in x:
                                if qch:
                                    out.append(ch if d <= 0 else " ")
                                    if bs:
                                        bs = False
                                    elif ch == "\\":
                                        bs = True
                                    elif ch == qch:
                                        qch = None
                                    continue
                                if ch in "'\"":
                                    qch = ch
                                if ch == "]":
                                    d -= 1
                                out.append(ch if d <= 0 else " ")
                                if ch == "[":
                                    d += 1
                            return "".join(out)
                        # the file's own `return [ ... ]` is the top level
                        mr = re.search(r"return\s*\[", src)
                        if mr:
                            src = src[mr.end():]
                        for pk in parents:
                            mp = re.search(r"['\"]" + re.escape(pk) + r"['\"]\s*=>\s*\[", _top(src))
                            if not mp:
                                return q.group(4) or ""
                            depth, i, qch = 1, mp.end(), None
                            while i < len(src) and depth:
                                ch = src[i]
                                if qch:
                                    if ch == "\\":
                                        i += 1
                                    elif ch == qch:
                                        qch = None
                                elif ch in "'\"":
                                    qch = ch
                                else:
                                    depth += {"[": 1, "]": -1}.get(ch, 0)
                                i += 1
                            src = src[mp.end():i - 1] + ","
                        src = _top(src)
                        mm = re.search(r"['\"]" + re.escape(key) + r"['\"]\s*=>\s*(?:'((?:[^'\\]|\\.)*)'|(-?\d+(?:\.\d+)?)|(true|false))\s*[,\]]", src)
                        if mm:
                            if mm.group(1) is not None:
                                return mm.group(1).replace("\\'", "'")
                            if mm.group(2) is not None:
                                return mm.group(2)
                            return "1" if mm.group(3) == "true" else ""
                        me = re.search(r"['\"]" + re.escape(key) + r"""['"]\s*=>\s*env\(\s*(['"])(\w+)\1\s*(?:,\s*(?:'((?:[^'\\]|\\.)*)'|(-?\d+)))?\s*\)\s*[,\]]""", src)
                        if me:
                            return ("env", me.group(2), (me.group(3) or "").replace("\\'", "'") if me.group(3) is not None else (me.group(4) or ""))
                        if re.search(r"['\"]" + re.escape(key) + r"['\"]\s*=>", src):
                            return None
                    return q.group(4) or ""  # missing key: the default, else null (prints nothing)
                def _cfgsub(esc):
                    def f(q):
                        v = _cfg(q)
                        if isinstance(v, tuple):
                            return ("{{ env('%s', '%s') }}" if esc else "{!! env('%s', '%s') !!}") % (v[1], v[2].replace("'", "\\'"))
                        return q.group(0) if v is None else (_html_esc(v) if esc else v)
                    return f
                _CFA = r"""config\(\s*(['"])([\w.-]+)\1\s*(?:,\s*(['"])((?:(?!\3).)*)\3\s*)?\)"""
                html = re.sub(r"\{\{\s*" + _CFA + r"\s*\}\}", _cfgsub(True), html)
                html = re.sub(r"\{!!\s*" + _CFA + r"\s*!!\}", _cfgsub(False), html)
                # @method('PUT'): Laravel's hidden method-spoofing field.
                html = re.sub(r"@method\(\s*(['\"])(GET|POST|PUT|PATCH|DELETE)\1\s*\)", lambda q: '<input type="hidden" name="_method" value="%s">' % q.group(2), html, flags=re.I)
                for _ in range(8):
                    _prev = html
                    html = re.sub(r"@if\s*\(\s*((?:[^(){}?'@]|\(\s*\$\w+\s*\)|\[\s*'\w+'\s*\])+?)\s*(===|!==|==|!=|<=|>=|<|>)\s*((?:[^(){}?'@]|\(\s*\$\w+\s*\)|\[\s*'\w+'\s*\])+?)\s*\)((?:(?!@if\b|@else\b|@endif\b).)*?)(?:@else((?:(?!@if\b|@endif\b).)*?))?@endif\b", _cif, html, flags=re.S)
                    if html == _prev:
                        break
                # {{ expr }} with integer/float arithmetic over literals and known $vars (e.g. {{ $n * 3 }}).
                def _arith(q):
                    if not re.search(r"[-+*/%]", q.group(1)):
                        return q.group(0)
                    r = _int_expr(q.group(1), data)
                    return q.group(0) if r is None else _h2.escape(str(r))
                html = re.sub(r"\{\{\s*([\w$\s+\-*/%().]+?)\s*\}\}", _arith, html)
            rq = []
            if html is not None:
                def _rq(q):
                    rq.append((q.group(2), q.group(4) or ""))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"\{\{\s*request\(\s*(['\"])(\w+)\1\s*(?:,\s*(['\"])([^'\"]*)\3\s*)?\)\s*\}\}", _rq, html)
                def _old(q):
                    rq.append(("old_esc", (q.group(2), q.group(4) or "")))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"\{\{\s*old\(\s*(['\"])(\w+)\1\s*(?:,\s*(['\"])([^'\"]*)\3\s*)?\)\s*\}\}", _old, html)
                # Laravel 11 @session('k') ... {{ $value }} ... @endsession == @if(session('k')) ... {{ session('k') }} ... @endif
                html = re.sub(r"@session\(\s*(['\"])([\w.-]+)\1\s*\)(.*?)@endsession\b", lambda q: "@if(session('%s'))%s@endif" % (q.group(2), re.sub(r"\{\{\s*\$value\s*\}\}", "{{ session('%s') }}" % q.group(2), q.group(3))), html, flags=re.S)
                def _sess(q):
                    rq.append(("sess_esc", (q.group(2), q.group(4) or "")))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"\{\{\s*session\(\s*(['\"])([\w.-]+)\1\s*(?:,\s*(['\"])([^'\"]*)\3\s*)?\)\s*\}\}", _sess, html)
                # app timezone from config/app.php: UTC, fixed-offset zones without DST, or "+09:00"; others stay TODO
                _tz_off = 0
                _cf = os.path.join(root, "config", "app.php")
                if os.path.exists(_cf):
                    _mt = re.search(r"['\"]timezone['\"]\s*=>\s*(?:env\(\s*['\"]APP_TIMEZONE['\"]\s*,\s*)?['\"]([\w/+:-]+)['\"]", open(_cf, encoding="utf-8").read())
                    if _mt:
                        _z = _mt.group(1)
                        _fixed = {"UTC": 0, "Etc/UTC": 0, "GMT": 0, "Asia/Tokyo": 32400, "Asia/Seoul": 32400, "Asia/Shanghai": 28800,
                                  "Asia/Taipei": 28800, "Asia/Hong_Kong": 28800, "Asia/Singapore": 28800, "Asia/Kolkata": 19800,
                                  "Asia/Bangkok": 25200, "Asia/Jakarta": 25200, "Asia/Dubai": 14400}
                        _mo = re.fullmatch(r"([+-])(\d\d):(\d\d)", _z)
                        _tz_off = _fixed.get(_z) if _z in _fixed else ((1 if _mo.group(1) == "+" else -1) * (int(_mo.group(2)) * 3600 + int(_mo.group(3)) * 60) if _mo else None)
                def _date(q, fmt):
                    if _tz_off is None:
                        return q.group(0)
                    rq.append(("date_fmt", (fmt, _tz_off)))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"""\{\{\s*date\(\s*(['"])([YymndjHGisDlNwMFghAa:/ .,-]+)\1\s*\)\s*\}\}""", lambda q: _date(q, q.group(2)), html)
                # Carbon properties: now()->year / month / day / hour / dayOfWeek (unpadded integers)
                _CP = {"year": "Y", "month": "n", "day": "j", "hour": "G", "dayOfWeek": "w", "minute": "\u00b5", "second": "\u00b6"}  # internal unpadded minute/second
                _CM = {"toDateString": "Y-m-d", "toDateTimeString": "Y-m-d H:i:s", "toTimeString": "H:i:s"}
                html = re.sub(r"\{\{\s*now\(\)\s*->\s*(toDateString|toDateTimeString|toTimeString)\(\)\s*\}\}", lambda q: _date(q, _CM[q.group(1)]), html)
                html = re.sub(r"\{\{\s*now\(\)\s*->\s*(year|month|day|hour|dayOfWeek|minute|second)\s*\}\}", lambda q: _date(q, _CP[q.group(1)]), html)
                html = re.sub(r"""\{\{\s*now\(\)\s*->\s*format\(\s*(['"])([YymndjHGisDlNwMFghAa:/ .,-]+)\1\s*\)\s*\}\}""", lambda q: _date(q, q.group(2)), html)
                def _envv(q):
                    rq.append(("env_esc" if q.group(1) == "{{" else "env_raw", (q.group(3), (q.group(4) or "").replace("\\'", "'"))))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"""(\{\{|\{!!)\s*env\(\s*(['"])(\w+)\2\s*(?:,\s*'((?:[^'\\]|\\.)*)'\s*)?\)\s*(?:\}\}|!!\})""",
                              lambda q: _envv(q) if (q.group(1) == "{{") == q.group(0).endswith("}}") else q.group(0), html)
                # @if(session('k')) ... [@else ...] @endif with plain bodies (they may show {{ session('k') }}).
                def _sessif(q):
                    tok = re.compile(chr(1) + r"RQ(\d+)" + chr(1))
                    def _ps(x):
                        out = []
                        for i, seg in enumerate(tok.split(x)):
                            if i % 2:
                                e = rq[int(seg)]
                                if e[0] != "sess_esc":
                                    raise ValueError
                                out.append(e)
                            elif seg:
                                if "{{" in seg or "{!!" in seg or re.search(r"(?<![\w@])@\w", seg) or chr(1) in seg:
                                    raise ValueError
                                out.append(("lit", seg))
                        return out
                    try:
                        tp, op = _ps(q.group(3)), _ps(q.group(4) or "")
                    except ValueError:
                        return q.group(0)
                    rq.append(("sess_if", (q.group(2), tp, op)))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                # @env('local') / @env(['a', 'b']) / @production ... [@else ...] @endenv / @endproduction (plain text bodies)
                def _envif(q):
                    def _lits(x):
                        # plain text plus runtime pieces already turned into RQ placeholders (old(), session(), @error ...)
                        out = []
                        for i, seg in enumerate(re.split(chr(1) + r"RQ(\d+)" + chr(1), x)):
                            if i % 2:
                                e = rq[int(seg)]
                                if e[0] not in ("old_esc", "err_first", "err_blk", "err_all", "err_if", "sess_esc", "sess_if", "csrf", "env_if", "env_esc", "env_raw", "date_fmt"):
                                    raise ValueError
                                out.append(e)
                            elif seg:
                                if "{{" in seg or "{!!" in seg or re.search(r"(?<![\w@])@\w", seg) or chr(1) in seg:
                                    raise ValueError
                                out.append(("lit", seg))
                        return out
                    try:
                        tp, op = _lits(q.group(3)), _lits(q.group(4) or "")
                    except ValueError:
                        return q.group(0)
                    envs = ["production"] if q.group(1) == "production" else re.findall(r"['\"]([\w.-]+)['\"]", q.group(2))
                    rq.append(("env_if", (envs, tp, op)))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"@if\s*\(\s*session\(\s*(['\"])([\w.-]+)\1\s*\)\s*\)((?:(?!@if\b|@else\b|@endif\b).)*?)(?:@else((?:(?!@if\b|@endif\b).)*?))?@endif\b", _sessif, html, flags=re.S)
                def _errf(q):
                    rq.append(("err_first", q.group(2)))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"\{\{\s*\$errors\s*->\s*first\(\s*(['\"])([\w.-]+)\1\s*\)\s*\}\}", _errf, html)
                # @csrf: the hidden _token field with the per-browser token (rporea_csrf cookie, made on first use).
                def _csrf(q):
                    rq.append(("csrf", ""))
                    return '<input type="hidden" name="_token" value="%sRQ%d%s" autocomplete="off">' % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"@csrf\b", _csrf, html)
                def _errb(q):
                    body = q.group(3)
                    segs = re.split(r"\{\{\s*\$message\s*\}\}", body)
                    if any("{{" in x or "{!!" in x or re.search(r"(?<![\w@])@\w", x) or chr(1) in x for x in segs):
                        return q.group(0)
                    parts = []
                    for i, x in enumerate(segs):
                        if i:
                            parts.append(("msg", ""))
                        if x:
                            parts.append(("lit", x))
                    rq.append(("err_blk", (q.group(2), parts)))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"@error\(\s*(['\"])([\w.-]+)\1\s*\)(.*?)@enderror\b", _errb, html, flags=re.S)
                def _plain(x):
                    return not ("{{" in x or "{!!" in x or re.search(r"(?<![\w@])@\w", x) or chr(1) in x)
                # @foreach($errors->all() as $e) ... {{ $e }} ... @endforeach: every flashed message, in order.
                def _erra(q):
                    segs = re.split(r"\{\{\s*\$" + q.group(1) + r"\s*\}\}", q.group(2))
                    if not all(_plain(x) for x in segs):
                        return q.group(0)
                    parts = []
                    for i, x in enumerate(segs):
                        if i:
                            parts.append(("msg", ""))
                        if x:
                            parts.append(("lit", x))
                    rq.append(("err_all", parts))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"@foreach\s*\(\s*\$errors\s*->\s*all\(\s*\)\s+as\s+\$(\w+)\s*\)(.*?)@endforeach\b", _erra, html, flags=re.S)
                # @if($errors->any()) / @if($errors->has('k')) ... [@else ...] @endif with plain bodies (the body may hold
                # the tokens made above, e.g. an @foreach over all messages).
                def _errif(q):
                    then, other = q.group(3), q.group(4) or ""
                    tok = re.compile(chr(1) + r"RQ(\d+)" + chr(1))
                    def _parts(x):
                        out = []
                        for i, seg in enumerate(tok.split(x)):
                            if i % 2:
                                e = rq[int(seg)]
                                if e[0] not in ("err_all", "err_first", "err_blk", "old_esc"):
                                    raise ValueError
                                out.append(e)
                            elif seg:
                                if not _plain(seg):
                                    raise ValueError
                                out.append(("lit", seg))
                        return out
                    try:
                        tp, op = _parts(then), _parts(other)
                    except ValueError:
                        return q.group(0)
                    rq.append(("err_if", (q.group(2) or "", tp, op)))
                    return "%sRQ%d%s" % (chr(1), len(rq) - 1, chr(1))
                html = re.sub(r"@if\s*\(\s*\$errors\s*->\s*(?:any\(\s*\)|has\(\s*(['\"])([\w.-]+)\1\s*\))\s*\)((?:(?!@if\b|@else\b|@endif\b).)*?)(?:@else((?:(?!@if\b|@endif\b).)*?))?@endif\b", _errif, html, flags=re.S)
                html = re.sub(r"@(env|production)\b(?:\s*\(\s*(\[[^\]]*\]|['\"][\w.-]+['\"])\s*\))?((?:(?!@(?:env|production|else|endenv|endproduction)\b).)*?)(?:@else((?:(?!@(?:endenv|endproduction)\b).)*?))?@end(?:env|production)\b", _envif, html, flags=re.S)
            # Only plain HTML views: any Blade syntax ({{ }}, {!! !!}, @directives) stays a 501 TODO.
            if html is not None and ("{{" in html or "{!!" in html or re.search(r"(?m)^\s*@\w", html) or re.search(r"(?<![\w@])@(?:if|elseif|else|endif|isset|endisset|unless|foreach|for|while|php|include|extends|section|yield|csrf|method)\b", html)):
                html = None
            if html is not None:
                html = html.replace("\x00LB\x00", "{{").replace("\x00LX\x00", "{!!").replace("\x00AT\x00", "@")
            if "{" in full:
                continue
            tr_v = None
            if html is not None:
                tparts = []
                for i, seg in enumerate(re.split(chr(1) + r"RQ(\d+)" + chr(1), html)):
                    if i % 2:
                        e = rq[int(seg)]
                        tparts.append(e if e[0] in ("old_esc", "err_first", "err_blk", "err_all", "err_if", "sess_esc", "sess_if", "csrf", "env_if", "env_esc", "env_raw", "date_fmt") else ("query_esc", e))
                    elif seg:
                        tparts.append(("lit", seg))
                tr_v = ("text", tparts or [("lit", "")])
            out.append(("GET", full, [], tr_v, os.path.relpath(vf, root).replace(os.sep, "/")))
        for m in re.finditer(r"Route::(redirect|permanentRedirect)\s*\(\s*(['\"])(.*?)\2\s*,\s*(['\"])(.*?)\4\s*(?:,\s*(\d{3})\s*)?\)", t, re.S):
            full = (prefix + "/" + m.group(3).strip("/")).rstrip("/") or "/"
            if "{" in full or "{" in m.group(5):
                continue
            code = 301 if m.group(1) == "permanentRedirect" else int(m.group(6) or 302)
            tr = ("redirect", m.group(5)) if code == 302 else ("status", code, ("redirect", m.group(5)))
            for mm in ("GET", "POST", "PUT", "DELETE"):
                out.append((mm, full, [], tr, rel))
        param_views = _param_views(root, rel, prefix)
        for m in _ROUTE.finditer(t):
            meth, path = m.group(1).upper(), m.group(3)
            full = (prefix + "/" + path.strip("/")).rstrip("/") or "/"
            params = [x.rstrip("?") for x in re.findall(r"\{(\w+\??)\}", full)]
            full = re.sub(r"\{(\w+)\??\}", r":\1", full)
            kind, h = _handler_body(t, m.end())
            src = rel
            body = None
            if kind == "body":
                body = h
            elif kind == "ctrl":
                body, cf = _controller_method(root, *h)
                src = cf or rel
            tr = translate(body, params) if body is not None else None
            if tr is None and meth == "GET":
                tr = param_views.get(full)
            for mm in (["GET", "POST", "PUT", "DELETE"] if meth == "ANY" else [meth]):
                out.append((mm, full, params, tr, src))
    return [(a, b, c, _resolve_names(tr, names), e) for a, b, c, tr, e in out]


def _resolve_names(tr, names):
    """('routeredir', name) -> ('redirect', path) for named routes without parameters; else None (501)."""
    if tr is None:
        return None
    if tr[0] == "routeredir":
        path = names.get(tr[1])
        if not path:
            return None
        args = dict(tr[2]) if len(tr) > 2 else {}
        parts = []
        for piece in re.split(r"(\{\w+\??\})", path):
            pm = re.fullmatch(r"\{(\w+)\??\}", piece)
            if not pm:
                if piece:
                    parts.append(("lit", piece))
            elif pm.group(1) in args:
                parts.append(args.pop(pm.group(1)))
            else:
                return None
        if args:  # Laravel appends leftover keys as a query string; literal values only
            from urllib.parse import quote
            for n, (key, (kind, v)) in enumerate(args.items()):
                parts.append(("lit", ("?" if n == 0 else "&") + quote(key, safe="") + "="))
                parts.append(("lit", quote(v, safe="")) if kind == "lit" else ("penc", v))
        return ("redirect", parts[0][1]) if all(k == "lit" for k, _ in parts) and len(parts) == 1 else ("redirectp", parts)
    if tr[0] in ("if", "ifhas"):
        a, b = _resolve_names(tr[4], names), _resolve_names(tr[5], names)
        return None if a is None or b is None else tr[:4] + (a, b)
    if tr[0] == "ifcond":
        a, b = _resolve_names(tr[2], names), _resolve_names(tr[3], names)
        return None if a is None or b is None else (tr[0], tr[1], a, b)
    if tr[0] == "valid":
        a = _resolve_names(tr[2], names)
        return None if a is None else (tr[0], tr[1], a)
    return tr


def _rs_str(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


_QUERY_HELPER = r"""/// Laravel `$request->input()`: query string merged with the body (form-urlencoded or a JSON object; body wins),
/// body capped at 1 MiB. JSON values keep their types (numbers, booleans, nested objects). Only built for handlers that read input.
async fn read_input(req: Request) -> std::collections::HashMap<String, serde_json::Value> {
    use http_body_util::BodyExt;
    let mut input: std::collections::HashMap<String, serde_json::Value> =
        hyper_compat::query_params(&req).into_iter().map(|(k, v)| (k, serde_json::Value::String(v))).collect();
    let ctype = req.headers().get("content-type").and_then(|v| v.to_str().ok()).unwrap_or("").to_ascii_lowercase();
    let limited = http_body_util::Limited::new(req.into_body(), 1 << 20);
    let Ok(body) = limited.collect().await.map(|c| c.to_bytes()) else { return input };
    if ctype.starts_with("application/json") {
        if let Ok(serde_json::Value::Object(m)) = serde_json::from_slice::<serde_json::Value>(&body) {
            for (k, v) in m {
                input.insert(k, v);
            }
        }
    } else if ctype.starts_with("application/x-www-form-urlencoded") {
        for kv in String::from_utf8_lossy(&body).split('&').filter(|kv| !kv.is_empty()) {
            let (k, v) = kv.split_once('=').unwrap_or((kv, ""));
            input.insert(form_decode(k), serde_json::Value::String(form_decode(v)));
        }
    }
    input
}

/// PHP 8 `$x == 'lit'` for a request value (strict `===` is a plain string comparison instead).
/// Numeric strings (optional surrounding whitespace, sign, decimals, exponent) compare as numbers.
fn php_loose_eq(v: Option<&serde_json::Value>, lit: &str) -> bool {
    fn num(s: &str) -> Option<f64> {
        let t = s.trim_matches(|c: char| matches!(c, ' ' | '\t' | '\n' | '\r' | '\x0b' | '\x0c'));
        let ok = !t.is_empty()
            && t.bytes().all(|b| b.is_ascii_digit() || matches!(b, b'+' | b'-' | b'.' | b'e' | b'E'))
            && t.bytes().any(|b| b.is_ascii_digit());
        if ok { t.parse::<f64>().ok() } else { None }
    }
    match v {
        None | Some(serde_json::Value::Null) => lit.is_empty(),
        Some(serde_json::Value::Bool(b)) => *b == !(lit.is_empty() || lit == "0"),
        Some(serde_json::Value::String(s)) => match (num(s), num(lit)) {
            (Some(a), Some(b)) => a == b,
            _ => s == lit,
        },
        Some(serde_json::Value::Number(n)) => match (n.as_f64(), num(lit)) {
            (Some(a), Some(b)) => a == b,
            _ => n.to_string() == lit,
        },
        _ => false,
    }
}

/// Laravel `withInput()`: the input as percent-encoded JSON in a short-lived cookie (capped at 3 KiB; larger input is not flashed).
fn flash_old_cookie(input: &std::collections::HashMap<String, serde_json::Value>) -> String {
    let json = serde_json::to_string(input).unwrap_or_default();
    let mut v = String::new();
    for b in json.bytes() {
        if b.is_ascii_alphanumeric() || b"-._~".contains(&b) { v.push(b as char) } else { v.push_str(&format!("%{:02X}", b)) }
    }
    if v.len() > 3072 { v.clear(); }
    format!("rporea_old={v}; Path=/; Max-Age=300; HttpOnly; SameSite=Lax")
}

/// A flashed value (already JSON) as a short-lived percent-encoded cookie (not sent above 3 KiB).
/// Laravel validation for one field (required / numeric / integer / string / nullable / min:N / max:N), default English messages.
fn validate_field(input: &std::collections::HashMap<String, serde_json::Value>, key: &str, rules: &[&str]) -> Vec<String> {
    let label = key.replace('_', " ");
    let text = match input.get(key) {
        None | Some(serde_json::Value::Null) => None,
        Some(serde_json::Value::String(t)) => Some(t.trim().to_string()),
        Some(o) => Some(o.to_string()),
    };
    let mut out = Vec::new();
    let t = match text.filter(|t| !t.is_empty()) {
        Some(t) => t,
        None => {
            if rules.contains(&"required") { out.push(format!("The {label} field is required.")); }
            if rules.contains(&"accepted") { out.push(format!("The {label} field must be accepted.")); }
            return out;
        }
    };
    let num = t.parse::<f64>().ok().filter(|n| n.is_finite());
    let by_num = num.is_some() && rules.iter().any(|r| *r == "numeric" || *r == "integer");
    let size = if by_num { num.unwrap() } else { t.chars().count() as f64 };
    for r in rules {
        if *r == "numeric" && num.is_none() { out.push(format!("The {label} field must be a number.")); }
        if *r == "integer" && t.parse::<i64>().is_err() { out.push(format!("The {label} field must be an integer.")); }
        if *r == "email" && !{ let mut sp = t.splitn(2, '@'); let (a, d) = (sp.next().unwrap_or(""), sp.next().unwrap_or("")); !a.is_empty() && !d.is_empty() && !d.contains('@') && !t.chars().any(|c| c.is_whitespace()) } { out.push(format!("The {label} field must be a valid email address.")); }
        if *r == "confirmed" && input.get(&format!("{key}_confirmation")).and_then(|v| v.as_str()).map(|c| c.trim()) != Some(t.as_str()) { out.push(format!("The {label} field confirmation does not match.")); }
        let unit = if by_num { "" } else { " characters" };
        if *r == "alpha" && !t.chars().all(|c| c.is_alphabetic()) { out.push(format!("The {label} field must only contain letters.")); }
        if *r == "alpha_num" && !t.chars().all(|c| c.is_alphanumeric()) { out.push(format!("The {label} field must only contain letters and numbers.")); }
        if let Some(list) = r.strip_prefix("in:") {
            if !list.split(',').any(|x| x == t) { out.push(format!("The selected {label} is invalid.")); }
        }
        if let Some(list) = r.strip_prefix("not_in:") {
            if list.split(',').any(|x| x == t) { out.push(format!("The selected {label} is invalid.")); }
        }
        if *r == "boolean" && !["true", "false", "1", "0"].contains(&t.as_str()) { out.push(format!("The {label} field must be true or false.")); }
        if *r == "accepted" && !["yes", "on", "1", "true"].contains(&t.as_str()) { out.push(format!("The {label} field must be accepted.")); }
        if *r == "lowercase" && t != t.to_lowercase() { out.push(format!("The {label} field must be lowercase.")); }
        if *r == "uppercase" && t != t.to_uppercase() { out.push(format!("The {label} field must be uppercase.")); }
        if *r == "url" && !{ let rest = t.strip_prefix("https://").or_else(|| t.strip_prefix("http://")); rest.map(|h| !h.is_empty() && !h.starts_with('/') && !t.chars().any(|c| c.is_whitespace())).unwrap_or(false) } { out.push(format!("The {label} field must be a valid URL.")); }
        if let Some(list) = r.strip_prefix("starts_with:") {
            if !list.split(',').any(|x| t.starts_with(x)) { out.push(format!("The {label} field must start with one of the following: {}.", list.replace(',', ", "))); }
        }
        if let Some(list) = r.strip_prefix("ends_with:") {
            if !list.split(',').any(|x| t.ends_with(x)) { out.push(format!("The {label} field must end with one of the following: {}.", list.replace(',', ", "))); }
        }
        if let Some(o) = r.strip_prefix("same:") {
            if input.get(o).and_then(|v| v.as_str()).map(|c| c.trim()) != Some(t.as_str()) { out.push(format!("The {label} field must match {}.", o.replace('_', " "))); }
        }
        if let Some(o) = r.strip_prefix("different:") {
            if input.get(o).and_then(|v| v.as_str()).map(|c| c.trim()) == Some(t.as_str()) { out.push(format!("The {label} field and {} must be different.", o.replace('_', " "))); }
        }
        if let Some(n) = r.strip_prefix("digits:") {
            if !t.bytes().all(|b| b.is_ascii_digit()) || t.len().to_string() != n { out.push(format!("The {label} field must be {n} digits.")); }
        }
        if let Some((a, b)) = r.strip_prefix("digits_between:").and_then(|x| x.split_once(',')) {
            let l = t.len();
            if !t.bytes().all(|c| c.is_ascii_digit()) || l < a.parse().unwrap_or(0) || l > b.parse().unwrap_or(0) { out.push(format!("The {label} field must be between {a} and {b} digits.")); }
        }
        if let Some(n) = r.strip_prefix("size:") {
            if size != n.parse::<f64>().unwrap_or(-1.0) { out.push(format!("The {label} field must be {n}{}.", if by_num { "" } else { " characters" })); }
        }
        if let Some((a, b)) = r.strip_prefix("between:").and_then(|x| x.split_once(',')) {
            if size < a.parse::<f64>().unwrap_or(0.0) || size > b.parse::<f64>().unwrap_or(0.0) { out.push(format!("The {label} field must be between {a} and {b}{unit}.")); }
        }
        if let Some(n) = r.strip_prefix("min:") {
            if size < n.parse::<f64>().unwrap_or(0.0) { out.push(format!("The {label} field must be at least {n}{unit}.")); }
        }
        if let Some(n) = r.strip_prefix("max:") {
            if size > n.parse::<f64>().unwrap_or(0.0) { out.push(format!("The {label} field must not be greater than {n}{unit}.")); }
        }
    }
    out
}

fn flash_cookie(name: &str, json: &str) -> String {
    let mut v = String::new();
    for b in json.bytes() {
        if b.is_ascii_alphanumeric() || b"-._~".contains(&b) { v.push(b as char) } else { v.push_str(&format!("%{:02X}", b)) }
    }
    if v.len() > 3072 { v.clear(); }
    format!("{name}={v}; Path=/; Max-Age=300; HttpOnly; SameSite=Lax")
}

/// A JSON object flashed in the named cookie on the previous request (empty when missing or malformed).
fn flashed(req: &Request, name: &str) -> serde_json::Map<String, serde_json::Value> {
    let pre = format!("{name}=");
    let raw = req.headers().get_all("cookie").iter().filter_map(|h| h.to_str().ok()).flat_map(|h| h.split(';')).find_map(|c| c.trim().strip_prefix(pre.as_str()).map(|v| v.to_string()));
    match raw.and_then(|v| serde_json::from_str::<serde_json::Value>(&form_decode(&v)).ok()) {
        Some(serde_json::Value::Object(m)) => m,
        _ => serde_json::Map::new(),
    }
}

/// Laravel's error bag flashed by `withErrors()`: [[key, [messages...]], ...] in the order they were given.
fn flashed_errs(req: &Request) -> Vec<(String, Vec<String>)> {
    let raw = req.headers().get_all("cookie").iter().filter_map(|h| h.to_str().ok()).flat_map(|h| h.split(';')).find_map(|c| c.trim().strip_prefix("rporea_err=").map(|v| v.to_string()));
    let Some(serde_json::Value::Array(items)) = raw.and_then(|v| serde_json::from_str::<serde_json::Value>(&form_decode(&v)).ok()) else { return Vec::new() };
    items.iter().filter_map(|it| {
        let pair = it.as_array()?;
        let k = pair.first()?.as_str()?.to_string();
        let msgs: Vec<String> = pair.get(1)?.as_array()?.iter().filter_map(|m| m.as_str()).map(|m| m.to_string()).collect();
        Some((k, msgs))
    }).collect()
}

/// Laravel `$errors->first('k')` / `@error('k')`: the first message for the key.
fn errs_get(errs: &[(String, Vec<String>)], k: &str) -> Option<String> {
    errs.iter().find(|(kk, _)| kk == k).and_then(|(_, m)| m.first().cloned())
}

/// Laravel `$errors->all()`: every message, keys in flashed order, each key's messages in order.
fn errs_all(errs: &[(String, Vec<String>)]) -> Vec<String> {
    errs.iter().flat_map(|(_, m)| m.iter().cloned()).collect()
}

/// The named cookie's value, if sent.
fn cookie_value(req: &Request, name: &str) -> Option<String> {
    let pre = format!("{name}=");
    req.headers().get_all("cookie").iter().filter_map(|h| h.to_str().ok()).flat_map(|h| h.split(';')).find_map(|c| c.trim().strip_prefix(pre.as_str()).map(|v| v.to_string()))
}

/// Laravel VerifyCsrfToken: 419 "Page Expired" unless the submitted token equals the cookie token (compared in constant time).
fn csrf_reject(path: &str, cookie: Option<&str>, header: Option<&str>, field: Option<&serde_json::Value>) -> Option<Response> {
    if std::env::var("RPOREA_CSRF").map(|v| v == "0").unwrap_or(false) || CSRF_EXCEPT.iter().any(|p| path_is(path, p)) {
        return None;
    }
    let sent = field.and_then(|v| v.as_str()).or(header);
    let ok = match (cookie, sent) {
        (Some(c), Some(t)) if c.len() == 40 && c.len() == t.len() => c.bytes().zip(t.bytes()).fold(0u8, |a, (x, y)| a | (x ^ y)) == 0,
        _ => false,
    };
    if ok { None } else { Some(hyper_compat::text_response(StatusCode::from_u16(419).unwrap(), "text/plain; charset=utf-8", "419 | Page Expired")) }
}

/// Laravel `$request->is($pattern)` on the path: leading/trailing '/' ignored, '*' matches anything (also '/').
fn path_is(path: &str, pat: &str) -> bool {
    let path = path.trim_matches('/');
    let pat = pat.trim_matches('/');
    let parts: Vec<&str> = pat.split('*').collect();
    if parts.len() == 1 {
        return path == pat;
    }
    let mut rest = path;
    for (i, part) in parts.iter().enumerate() {
        if i == 0 {
            let Some(r) = rest.strip_prefix(part) else { return false };
            rest = r;
        } else if i == parts.len() - 1 {
            return rest.ends_with(part);
        } else {
            let Some(at) = rest.find(part) else { return false };
            rest = &rest[at + part.len()..];
        }
    }
    true
}

/// Laravel `csrf_token()`: the token from the rporea_csrf cookie, or a fresh random 40-character one (true when new).
fn csrf_token(req: &Request) -> (String, bool) {
    let old = req.headers().get_all("cookie").iter().filter_map(|h| h.to_str().ok()).flat_map(|h| h.split(';')).find_map(|c| c.trim().strip_prefix("rporea_csrf=").map(|v| v.to_string()));
    if let Some(t) = old.filter(|t| t.len() == 40 && t.bytes().all(|b| b.is_ascii_alphanumeric())) {
        return (t, false);
    }
    const A: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789";
    let mut b = [0u8; 40];
    getrandom::getrandom(&mut b).expect("OS random source");
    (b.iter().map(|x| A[(*x as usize) % A.len()] as char).collect(), true)
}

fn err_first(errs: &[(String, Vec<String>)], k: &str) -> String {
    errs_get(errs, k).unwrap_or_default()
}

/// Laravel `old()`: the input flashed by `withInput()` on the previous request.
fn old_input(req: &Request) -> serde_json::Map<String, serde_json::Value> {
    let raw = req.headers().get_all("cookie").iter().filter_map(|h| h.to_str().ok()).flat_map(|h| h.split(';')).find_map(|c| c.trim().strip_prefix("rporea_old=").map(|v| v.to_string()));
    match raw.and_then(|v| serde_json::from_str::<serde_json::Value>(&form_decode(&v)).ok()) {
        Some(serde_json::Value::Object(m)) => m,
        _ => serde_json::Map::new(),
    }
}

fn form_decode(s: &str) -> String {
    let b = s.as_bytes();
    let mut out = Vec::with_capacity(b.len());
    let mut i = 0;
    while i < b.len() {
        if b[i] == b'+' {
            out.push(b' ');
        } else if b[i] == b'%' && i + 3 <= b.len() {
            match std::str::from_utf8(&b[i + 1..i + 3]).ok().and_then(|h| u8::from_str_radix(h, 16).ok()) {
                Some(v) => { out.push(v); i += 2; }
                None => out.push(b'%'),
            }
        } else {
            out.push(b[i]);
        }
        i += 1;
    }
    String::from_utf8_lossy(&out).into_owned()
}

"""


def _uses_input(tr) -> bool:
    if tr[0] == "raw":
        return tr[2]
    if tr[0] == "if":
        return _uses_input(tr[4]) or _uses_input(tr[5])
    if tr[0] == "ifhas":
        return True
    if tr[0] == "ifcond":
        return True
    if tr[0] == "status":
        return _uses_input(tr[2])
    if tr[0] == "back":
        return len(tr) > 1
    if tr[0] == "backx":
        return tr[1] is not None
    if tr[0] == "goto":
        return True
    if tr[0] == "valid":
        return True
    if tr[0] == "backw":
        return any(not isinstance(v, str) and (v[0] == "in" or (v[0] == "cat" and "'in'" in repr(v[1]))) for _, v in tr[1])
    if tr[0] == "hdr":
        return _uses_input(tr[2])
    return tr[0] == "input_all" or (tr[0] == "text" and any(k in ("query", "query_esc") for k, _ in tr[1]))


def _prune_helpers(helpers: str, code: str) -> str:
    """Keep only the top-level helper items reachable from `code`, so the generated file stays readable."""
    items, cur = [], []
    for line in helpers.split("\n"):
        cur.append(line)
        head = line.startswith(("const ", "static ", "fn ", "use "))
        if line in ("}", "];") or (head and line.endswith((";", "}"))):
            items.append("\n".join(cur).strip("\n"))
            cur = []
    named = []
    for item in items:
        m = re.search(r"^(?:pub )?(?:async )?(?:fn|const|static|struct|enum) +(\w+)", item, re.M)
        named.append((m.group(1) if m else None, item))
    keep, text, grew = set(), code, True
    while grew:
        grew = False
        for i, (name, item) in enumerate(named):
            if i not in keep and (name is None or re.search(r"\b%s\b" % name, text)):
                keep.add(i)
                text += "\n" + item
                grew = True
    return "".join(item + "\n\n" for i, (_, item) in enumerate(named) if i in keep)


def render_main(rts: list, laravel: bool = True, csrf_except=()) -> str:
    fns, ats, by_path = [], [], {}
    def _web(path):
        # Laravel's web-middleware behaviours (CSRF, method spoofing) apply only to Laravel apps, outside /api.
        return laravel and not (path == "/api" or path.startswith("/api/"))
    # Laravel method spoofing: a form POST with _method=PUT/PATCH/DELETE runs that route's handler (web routes only).
    spoof = {}
    for meth, path, params, tr, src in rts:
        if meth in ("PUT", "PATCH", "DELETE") and tr is not None and _web(path):
            spoof.setdefault(path, {}).setdefault(meth, _leaf_rs(tr))
    rts = list(rts)
    for path in spoof:
        if not any(m == "POST" and p == path for m, p, *_ in rts):
            rts.append(("POST", path, [], ("__405__",), "(method spoofing)"))
    def _dispatch(path):
        arms = " ".join("Some(%s) => return { %s }," % (_rs_str(m), core) for m, core in spoof[path].items())
        return "match input.get(\"_method\").and_then(|v| v.as_str()).map(|m| m.to_ascii_uppercase()).as_deref() { %s _ => {} }" % arms + chr(10) + "    "
    for i, (meth, path, params, tr, src) in enumerate(rts):
        name = "h%d" % i
        disp = meth == "POST" and path in spoof
        if tr is None and not disp:
            msg = "TODO: port %s %s from %s (Laravel)" % (meth, path, src)
            body = "hyper_compat::text_response(StatusCode::NOT_IMPLEMENTED, \"text/plain; charset=utf-8\", %s)" % _rs_str(msg)
        else:
            if tr is None:
                body = "hyper_compat::text_response(StatusCode::NOT_IMPLEMENTED, \"text/plain; charset=utf-8\", %s)" % _rs_str("TODO: port %s %s from %s (Laravel)" % (meth, path, src))
            elif tr == ("__405__",):
                body = "hyper_compat::text_response(StatusCode::METHOD_NOT_ALLOWED, \"text/plain; charset=utf-8\", \"405 | Method Not Allowed\")"
            else:
                body = _leaf_rs(tr)
            if disp:
                body = _dispatch(path) + body
            web_write = meth in ("POST", "PUT", "PATCH", "DELETE") and _web(path)
            if disp or (tr not in (None, ("__405__",)) and _uses_input(tr)) or web_write:
                body = "let input = read_input(req).await;"+chr(10)+"    " + body
            if web_write:
                # Laravel VerifyCsrfToken on web routes: _token (body) or X-CSRF-TOKEN must equal the rporea_csrf cookie, else 419.
                # Turned off with RPOREA_CSRF=0.
                body = ("let csrf_path = req.uri().path().to_string(); let csrf_cookie = cookie_value(&req, \"rporea_csrf\"); let csrf_hdr = req.headers().get(\"x-csrf-token\").and_then(|v| v.to_str().ok()).map(|v| v.to_string());"
                        + chr(10) + "    " + body.replace("let input = read_input(req).await;", "let input = read_input(req).await;" + chr(10) + "    if let Some(r) = csrf_reject(&csrf_path, csrf_cookie.as_deref(), csrf_hdr.as_deref(), input.get(\"_token\")) { return r; }", 1))
            if "back_referer" in body:
                body = "let back_referer = req.headers().get(\"referer\").and_then(|v| v.to_str().ok()).unwrap_or(\"/\").to_string();"+chr(10)+"    " + body
        fns.append("/// %s %s <- %s\n#[open_runo_poem_compat_macro::handler]\nasync fn %s(req: Request, params: Params) -> Response {\n    let _ = (&req, &params);\n    %s\n}\n" % (meth, path, src, name, body))
        helper = {"GET": "get", "POST": "post", "PUT": "put", "PATCH": "patch", "DELETE": "delete"}.get(meth)
        if helper:
            by_path.setdefault(path, []).append("%s(%s())" % (helper, name))
    for path, hs in by_path.items():
        for h in hs:
            ats.append("        .at(%s, %s)" % (_rs_str(path), h))
    return ("//! 2RPoRea が PHP(Laravel) から生成した RPoem サーバー。訳せた return だけ本体あり、他は 501。\n"
            "#![allow(unused_variables, unused_imports, dead_code)]\n"
            "use open_runo_poem_compat::{delete, get, hyper_compat, patch, post, put, Params, Request, Response, Route, Server, StatusCode, TcpListener};\n\n"
            + _prune_helpers(_QUERY_HELPER + "/// Laravel CSRF `except` paths (validateCsrfTokens(except:) / VerifyCsrfToken::$except), full URLs left out.\nconst CSRF_EXCEPT: &[&str] = &[%s];\n\n" % ", ".join(_rs_str(x) for x in csrf_except), "\n".join(fns)) + "\n".join(fns) +
            "\n#[tokio::main]\nasync fn main() {\n    let port: u16 = std::env::var(\"PORT\").ok().and_then(|p| p.parse().ok()).unwrap_or(3002);\n"
            "    let app = Route::new()\n" + "\n".join(ats) + ";\n"
            "    let (addr, handle) = Server::new(TcpListener::bind(([127, 0, 0, 1], port))).run(app).await.expect(\"bind\");\n"
            "    println!(\"listening on {addr}\");\n    handle.await.ok();\n}\n")


def csrf_except(root: str) -> list:
    """Paths excluded from CSRF checks: Laravel 11 bootstrap/app.php validateCsrfTokens(except: [...]) and
    Laravel 10 app/Http/Middleware/VerifyCsrfToken.php $except. Literal strings only; full URLs are skipped."""
    out = []
    for rel, rx in (("bootstrap/app.php", r"validateCsrfTokens\(\s*except\s*:\s*\[([^\]]*)\]"),
                    ("app/Http/Middleware/VerifyCsrfToken.php", r"\$except\s*=\s*\[([^\]]*)\]")):
        p = os.path.join(root, rel)
        if os.path.exists(p):
            m = re.search(rx, _strip_comments(open(p, encoding="utf-8", errors="replace").read()))
            if m:
                out += [x for t in re.findall(r"'([^'\\]*)'|\"([^\"\\]*)\"", m.group(1)) for x in t if x and "://" not in x]
    return out


def write(root: str, out: str, rpoem_path: str = "F:/RPoem") -> dict:
    rts = routes(root)
    rp = os.path.abspath(rpoem_path).replace("\\", "/")
    os.makedirs(os.path.join(out, "src"), exist_ok=True)
    main_rs = render_main(rts, csrf_except=csrf_except(root))
    extra = "".join('%s = "%s"\n' % (c, v) for c, v, mark in
                    (("getrandom", "0.2", "getrandom::"), ("http-body-util", "0.1", "http_body_util::")) if mark in main_rs)
    with open(os.path.join(out, "Cargo.toml"), "w", encoding="utf-8", newline="\n") as f:
        f.write('[package]\nname = "php-ported"\nversion = "0.1.0"\nedition = "2021"\n\n[dependencies]\n'
                'open-runo-poem-compat = { path = "%s/crates/open-runo-poem-compat" }\n'
                'open-runo-poem-compat-macro = { path = "%s/crates/open-runo-poem-compat-macro" }\n'
                '%sserde_json = "1"\ntokio = { version = "1", features = ["rt-multi-thread", "macros", "net"] }\n' % (rp, rp, extra))
    with open(os.path.join(out, "src", "main.rs"), "w", encoding="utf-8", newline="\n") as f:
        f.write(main_rs)
    done = sum(1 for r in rts if r[3] is not None)
    return {"routes": len(rts), "translated": done, "todo": len(rts) - done,
            "patch": sum(1 for r in rts if r[0] == "PATCH")}


def _int_expr(src, data):
    """Evaluate a PHP integer expression with + - * / % and parentheses over literals and known $vars.

    Returns the decimal text, or None when it is not purely integer or PHP would differ (inexact /, division by 0)."""
    toks = re.findall(r"\s*(\d+\.\d+|\d+|\$\w+|[-+*/%()])", src)
    if re.sub(r"\s", "", src) != "".join(toks):
        return None
    vals = []
    for t in toks:
        if t[0] == "$":
            v = data.get(t[1:])
            if not isinstance(v, str) or not re.fullmatch(r"-?\d+(?:\.\d+)?", v):
                return None
            vals.append(float(v) if "." in v else int(v))
        else:
            vals.append(int(t) if t.isdigit() else float(t) if t[0].isdigit() else t)
    pos = [0]

    class _Bad(Exception):
        pass

    def peek():
        return vals[pos[0]] if pos[0] < len(vals) else None

    def take():
        pos[0] += 1
        return vals[pos[0] - 1]

    def atom():
        t = take() if peek() is not None else None
        if t == "(":
            r = add()
            if take() != ")":
                raise _Bad
            return r
        if t == "-":
            return -atom()
        if t == "+":
            return atom()
        if isinstance(t, (int, float)):
            return t
        raise _Bad

    def mul():
        r = atom()
        while peek() in ("*", "/", "%"):
            o, x = take(), atom()
            if o == "*":
                r *= x
            elif x == 0 or (o == "%" and (isinstance(r, float) or isinstance(x, float))):
                raise _Bad
            elif o == "/" and (isinstance(r, float) or isinstance(x, float) or r % x):
                r = r / x
            elif o == "/":
                r = r // x if (r >= 0) == (x > 0) else -(abs(r) // abs(x))
            else:
                r = abs(r) % abs(x) * (1 if r >= 0 else -1)
        return r

    def add():
        r = mul()
        while peek() in ("+", "-"):
            o, x = take(), mul()
            r = r + x if o == "+" else r - x
        return r

    try:
        r = add()
    except (_Bad, IndexError):
        return None
    if pos[0] != len(vals):
        return None
    if isinstance(r, float):
        if r != r or abs(r) >= 1e14 or (r != 0 and abs(r) < 1e-4):
            return None
        return format(r, ".14g")
    return str(r)


def _php_array(src):
    """Parse a PHP array literal of single-quoted strings, nested lists and 'key' => value pairs.

    Returns a list (no keys) or a dict (all keys given), or None when anything else appears."""
    pos = [0]

    def ws():
        while pos[0] < len(src) and src[pos[0]].isspace():
            pos[0] += 1

    def string():
        m = re.compile(r"'([^'\\]*)'").match(src, pos[0])
        if not m:
            return None
        pos[0] = m.end()
        return m.group(1)

    def value():
        ws()
        if src.startswith("[", pos[0]):
            return array()
        m = re.compile(r"-?\d+(?![\w.])").match(src, pos[0])
        if m:
            # integer literal (e.g. 'n' => 1): kept as int; callers that only handle strings skip it.
            pos[0] = m.end()
            return int(m.group(0))
        return string()

    def array():
        pos[0] += 1
        items, keys = [], []
        while True:
            ws()
            if src.startswith("]", pos[0]):
                pos[0] += 1
                break
            v = value()
            if v is None:
                return None
            ws()
            if src.startswith("=>", pos[0]):
                if not isinstance(v, str):
                    return None
                pos[0] += 2
                k, v = v, value()
                if v is None:
                    return None
                keys.append(k)
            else:
                keys.append(None)
            items.append(v)
            ws()
            if src.startswith(",", pos[0]):
                pos[0] += 1
            elif not src.startswith("]", pos[0]):
                return None
        if all(k is None for k in keys):
            return items
        if any(k is None for k in keys):
            return None
        return dict(zip(keys, items))

    ws()
    if not src.startswith("[", pos[0]):
        return None
    r = array()
    ws()
    return r if pos[0] == len(src) else None
