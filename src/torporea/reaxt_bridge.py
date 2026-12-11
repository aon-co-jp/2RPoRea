"""Flask / Bottle / Perl routes -> typed Reaxt actions (RPoRea).

Works on the response trees that pyweb.py / perl.py build (the same trees the RPoem output is made from):
  * input: a `wire_struct!` with one `String` field per path parameter and one `Option<String>` per query
    value the handler reads (Connect passes them in the JSON body, e.g. `{"name":"x","q":null}`);
  * output: `String` for text, or typed `wire_struct!` structs for JSON (bool/i64/f64/String, `Option<String>`
    for null and optional query values, `Vec<T>` for uniform arrays);
  * branches (`if`/`elif`/`else`, `not`/`and`/`or`, `==`/`!=`, truthiness) become Rust `if`s;
  * 4xx/5xx leaves and `abort` become `Err(Denied::new(N, msg))`; one 2xx status other than 200 uses
    `action_status`; literal headers on a single-leaf handler use `action_reply`;
  * Flask/Bottle int converters parse the `String` field and answer 404 like the original.
Request bodies (form / JSON), mixed success types and anything else are not expressible as one typed action
and stay 501 TODO actions; the RPoem backend keeps the full translation.
"""
from __future__ import annotations

import json
import re

from . import perl, pyweb

_KW = set("as break const continue crate else enum extern false fn for if impl in let loop match mod move mut pub ref "
          "return self Self static struct super trait true type unsafe use where while async await dyn".split())
_ID = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class _No(Exception):
    pass


def rs(s):
    return json.dumps(s, ensure_ascii=False)


class _Gen:
    def __init__(self, mn, params, ints, none_text):
        self.mn, self.params, self.ints, self.none_text = mn, params, ints, none_text
        self.query = []
        self.defs = []
        self.jconf = set()  # JSON keys used as two types (501)
        self.jorder = []  # JSON keys typed LightValue on first use
        self.jtype = {}  # JSON body key -> "i64" | "String" (decided by how the handler uses it)

    def _field(self, n):
        if not _ID.match(n) or n in _KW:
            raise _No("field name")
        return n

    def q(self, n):
        if isinstance(n, tuple):  # Bottle request.params: query and form arrive as one Connect input field
            n = n[1]
        n = self._field(n)
        if n in self.params:
            raise _No("query name clashes with a path parameter")
        if n not in self.query:
            self.query.append(n)
        return "i.%s" % n

    def j(self, n):
        n = self._field(n)
        if n in self.params:
            raise _No("JSON key clashes with a path parameter")
        if n in self.query:
            raise _No("JSON key clashes with a query/form field")
        if n not in self.jtype:
            if n in self.jconf:
                raise _No("JSON value used as two types")
            # only echoed or tested for truth: the original accepts any JSON type, so pass the value through as is
            self.jtype[n] = LV
            self.jorder.append(n)
        return "i.%s" % n

    def int_(self, x):
        k = x[0]
        if k == "pint":
            return "p_%s" % x[1]
        if k == "ilit":
            return "(%di64)" % x[1]
        if k == "qint":
            n, d = x[1]
            return "%s.as_deref().and_then(|v| v.trim().parse::<i64>().ok()).unwrap_or(%di64)" % (self.q(n), d)
        if k in ("+", "-", "*"):
            return "(%s).wrapping_%s(%s)" % (self.int_(x[1]), {"+": "add", "-": "sub", "*": "mul"}[k], self.int_(x[2]))
        raise _No("int")

    def string(self, parts):
        out = []
        for k, v in parts:
            if k == "lit":
                out.append("s.push_str(%s);" % rs(v))
            elif k == "param":
                out.append("s.push_str(&i.%s);" % self._field(v))
            elif k == "int":
                out.append("s.push_str(&%s.to_string());" % self.int_(v))
            elif k == "hdr":  # request header, read from the Connect call's own headers (Ctx::header)
                n, d = v
                out.append("s.push_str(c.header(%s).unwrap_or(%s));" % (rs(n), rs(self.none_text if d is None else d)))
            elif k in ("json", "jq"):  # Flask/Bottle JSON value, Mojolicious $c->req->json->{k}
                n, d = v
                dd = rs(self.none_text if d is None else d)
                if self.jtype.get(n) == "i64":
                    out.append("s.push_str(&%s.map(|x| x.to_string()).unwrap_or_else(|| %s.to_string()));" % (self.j(n), dd))
                else:
                    out.append("s.push_str(%s.as_deref().unwrap_or(%s));" % (self.j(n), dd))
            elif k in ("query", "form"):
                # a form field arrives as one more Option<String> input field (Connect sends one JSON object)
                n, d = v
                out.append("s.push_str(%s.as_deref().unwrap_or(%s));" % (self.q(n), rs(self.none_text if d is None else d)))
            else:
                raise _No("body value")
        return "{ let mut s = String::new(); %s s }" % " ".join(out)

    # ---- typed JSON: (rust type, rust expr)
    def typed(self, v, name):
        k = v[0]
        if k == "lit":
            x = v[1]
            if x is None:
                return "Option<String>", "None"
            if isinstance(x, bool):
                return "bool", "true" if x else "false"
            if isinstance(x, int):
                return "i64", "%di64" % x
            if isinstance(x, float):
                t = repr(x)
                return "f64", (t if ("." in t or "e" in t) else t + ".0") + "f64"
            if isinstance(x, str):
                return "String", "%s.to_string()" % rs(x)
            if isinstance(x, (list, dict)):
                return self.typed(_lift(x), name)
            raise _No("literal")
        if k == "str":
            return "String", self.string(v[1])
        if k == "int":
            return "i64", self.int_(v[1])
        if k == "jqopt":  # Mojolicious $c->req->json->{k} echoed into JSON: any JSON type, passed through
            e = self.j(v[1])
            return "Option<%s>" % self.jtype[self._field(v[1])], "%s.clone()" % e
        if k == "bval" and v[1] == "json":
            e = self.j(v[2])
            return "Option<%s>" % self.jtype[v[2]], "%s.clone()" % e
        if k == "qopt" or (k == "bval" and v[1] == "form"):
            return "Option<String>", "%s.clone()" % self.q(v[1] if k == "qopt" else v[2])
        if k == "list":
            if not v[1]:
                raise _No("empty array")
            items = [self.typed(x, name + "Item") for x in v[1]]
            if any(t != items[0][0] for t, _ in items):
                raise _No("mixed array")
            return "Vec<%s>" % items[0][0], "vec![%s]" % ", ".join(e for _, e in items)
        if k == "dict":
            if not v[1]:
                raise _No("empty object")
            fields = []
            for key, x in v[1]:
                if not _ID.match(key) or key in _KW:
                    raise _No("key " + key)
                t, e = self.typed(x, name + key[:1].upper() + key[1:])
                fields.append((key, t, e))
            decl = ", ".join("%s: %s" % (f, t) for f, t, _ in fields)
            d = "    #[derive(Debug)]\n    #[allow(non_snake_case, dead_code)]\n    struct %s { %s }\n    reaxt_actions::wire_struct!(%s { %s });" % (name, decl, name, decl)
            if d not in self.defs:
                self.defs.append(d)
            return name, "%s { %s }" % (name, ", ".join("%s: %s" % (f, e) for f, _, e in fields))
        raise _No(k)

    def cond(self, c):
        k = c[0]
        if k == "not":
            return "!(%s)" % self.cond(c[1])
        if k in ("and", "or"):
            return "(%s %s %s)" % (self.cond(c[1]), "&&" if k == "and" else "||", self.cond(c[2]))
        v = c[1]
        if k == "truthy":
            if v[0] == "int":
                return "(%s != 0)" % self.int_(v[1])
            if v[0] == "qopt" or (v[0] == "bval" and v[1] == "form"):
                return "%s.as_deref().is_some_and(|t| !t.is_empty())" % self.q(v[1] if v[0] == "qopt" else v[2])
            if v[0] == "str":
                return "!%s.is_empty()" % self.string(v[1])
            if v[0] == "bval" and v[1] == "json":
                e = self.j(v[2])
                if self.jtype[v[2]] == LV:
                    return "%s.as_ref().is_some_and(|v| { use reaxt_actions::LightValue as V; match v { V::Null => false, V::Bool(b) => *b, V::Number(n) => *n != 0.0, V::Str(s) => !s.is_empty(), V::Array(a) => !a.is_empty(), V::Object(o) => !o.is_empty() } })" % e
                return ("%s.is_some_and(|n| n != 0)" if self.jtype[v[2]] == "i64" else "%s.as_deref().is_some_and(|t| !t.is_empty())") % e
            raise _No("truthy")
        lit = c[2]
        if v[0] == "bval" and v[1] == "json":
            e = self.j(v[2])
            want = "i64" if isinstance(lit, int) and not isinstance(lit, bool) else "String"
            if self.jtype[v[2]] != want:
                raise _No("JSON value used as two types")
            e = "(%s == Some(%di64))" % (e, lit) if want == "i64" else "(%s.as_deref() == Some(%s))" % (e, rs(lit))
            return e if k == "eq" else "!" + e
        if isinstance(lit, int) and not isinstance(lit, bool):
            if v[0] != "int":
                raise _No("int compare")
            e = "(%s == %di64)" % (self.int_(v[1]), lit)
        elif v[0] == "hopt":  # Perl gate on a request header (undef eq "")
            e = "(c.header(%s).unwrap_or(\"\") == %s)" % (rs(v[1]), rs(lit))
        elif v[0] == "qopt" and len(c) > 3 and c[3] == "perl":
            e = "(%s.as_deref().unwrap_or(\"\") == %s)" % (self.q(v[1]), rs(lit))  # Perl: undef eq ""
        elif v[0] == "qopt":
            e = "(%s.as_deref() == Some(%s))" % (self.q(v[1]), rs(lit))
        elif v[0] == "str":
            e = "(%s == %s)" % (self.string(v[1]), rs(lit))
        else:
            raise _No("compare")
        return e if k == "eq" else "!" + e


def _lift(x):
    if isinstance(x, dict):
        return ("dict", [(k, _lift(v)) for k, v in x.items()])
    if isinstance(x, list):
        return ("list", [_lift(v) for v in x])
    return ("lit", x)


LV = "reaxt_actions::LightValue"


def _json_types(node, out):
    """Type JSON body keys by use: compared with an int literal -> i64; compared with a string or joined into
    text -> String. A key used both ways is left out (the action is then 501)."""
    def put(k, ty):
        out[k] = ty if out.get(k, ty) == ty else None
    if isinstance(node, tuple):
        if len(node) == 3 and node[0] in ("eq", "ne") and isinstance(node[1], tuple) and node[1][:2] == ("bval", "json"):
            lit = node[2]
            put(node[1][2], "i64" if isinstance(lit, int) and not isinstance(lit, bool) else "String")
        if len(node) == 2 and node[0] in ("json", "jq") and isinstance(node[1], tuple) and len(node[1]) == 2 and isinstance(node[1][0], str):
            put(node[1][0], "String")  # a text part ("json", (key, default))
        for x in node:
            _json_types(x, out)
    elif isinstance(node, list):
        for x in node:
            _json_types(x, out)
    return out


def _leaves(node):
    if node[0] == "dguard":
        return _leaves(node[1])  # Connect input is always valid JSON
    if node[0] == "jguard":
        return _leaves(node[2])  # a Connect input is always JSON, so the 415/500 check never fires
    if node[0] == "if":
        return _leaves(node[2]) + _leaves(node[3])
    return [node]


def _err_msg(leaf):
    kind, v, status, _ = leaf
    if kind == "abort":
        return v
    if kind == "text" and all(k == "lit" for k, _ in v):
        return "".join(x for _, x in v)
    if kind == "json":
        val = v
        if val[0] == "lit":
            val = _lift(val[1])
        if val[0] == "dict":
            for key in ("error", "message", "msg"):
                for kk, x in val[1]:
                    if kk == key and x[0] == "lit" and isinstance(x[1], str):
                        return x[1]
        try:
            from .rsemit import const, is_const
            if is_const(val):
                return json.dumps(const(val), ensure_ascii=False, separators=(",", ":"))
        except Exception:
            pass
    raise _No("dynamic error body")


def emit_tree(mn, path, node, ints, none_text, checks=(), fields=None):
    """(defs, (tin, tout), closure, notes) or None."""
    params = list(fields) if fields is not None else re.findall(r"[:*](\w+)", path)
    g = _Gen(mn, params, ints, none_text)
    try:
        for p in params:
            g._field(p)
        for n, ty in _json_types(node, {}).items():
            if ty:
                g.jtype[g._field(n)] = ty
            else:
                g.jconf.add(g._field(n))
        oks = [l for l in _leaves(node) if l[0] != "abort" and l[2] < 400]
        statuses = {l[2] for l in oks} or {200}
        if any(not 200 <= s < 300 for s in statuses):
            raise _No("3xx/1xx status")
        kinds = {l[0] for l in oks}
        if len(kinds) > 1:
            raise _No("mixed text/json")
        headers = [h for l in oks for h in l[3]]
        reply = bool(headers)
        status_mode = statuses != {200}
        tout = None

        def leaf(l):
            nonlocal tout
            kind, v, status, hs = l
            if kind == "abort" or status >= 400:
                return "Err(reaxt::backend::Denied::new(%d, %s))" % (status, rs(_err_msg(l)))
            if kind == "text":
                t, e = "String", g.string(v)
            else:
                t, e = g.typed(v, mn + "Out")
            if tout is None:
                tout = t
            elif tout != t:
                raise _No("different success types")
            if reply:
                return "Ok(reaxt_actions::ActionReply::status(%d, %s)%s)" % (status, e, "".join(".header(%s, %s)" % (rs(k), rs(x)) for k, x in hs))
            if status_mode:
                return "Ok((%d, %s))" % (status, e)
            return "Ok(%s)" % e

        def walk(n):
            if n[0] == "jguard":
                return walk(n[2])
            if n[0] == "dguard":
                return walk(n[1])
            if n[0] == "if":
                return "if %s { %s } else { %s }" % (g.cond(n[1]), walk(n[2]), walk(n[3]))
            return leaf(n)

        body = walk(node)
        if tout is None:
            tout = "String"  # only error leaves (e.g. abort(410))
        pre = "".join(
            "let p_%s: i64 = if !i.%s.is_empty() && i.%s.bytes().all(|b| b.is_ascii_digit()) { match i.%s.parse() { Ok(x) => x, Err(_) => return Err(reaxt::backend::Denied::new(404, \"Not Found\")) } } else { return Err(reaxt::backend::Denied::new(404, \"Not Found\")) }; " % (n, n, n, n)
            for n in ints)
        # Dancer regex captures: a value outside the capture's class answers 404 (the input stays a String)
        # inputs are characters already (no percent-decoding); a list restriction is a membership test
        pre += "".join(
            ("if !{ let v = &i.%s; %s } { return Err(reaxt::backend::Denied::new(404, \"Not Found\")); } " % (n, cond[4:].replace("v.as_str()", "v.as_str()")))
            if cond.startswith("LIT:") else
            "if !(!i.%s.is_empty() && i.%s.chars().all(|c| %s)) { return Err(reaxt::backend::Denied::new(404, \"Not Found\")); } "
            % (n, n, cond) for n, cond in checks)
        for key, fn in (("_nd(c)", perl.ND_FN), ("_w(c)", perl.W_FN)):
            if key in pre:
                g.defs.append("    " + fn)
    except _No:
        return None
    fields = ["%s: String" % p for p in params] + ["%s: Option<String>" % q for q in g.query] \
        + ["%s: Option<%s>" % (n, ty) for n, ty in g.jtype.items()]
    defs = list(g.defs)
    if fields:
        tin = mn + "In"
        decl = ", ".join(fields)
        defs.insert(0, "    #[derive(Debug)]\n    #[allow(non_snake_case, dead_code)]\n    struct %s { %s }\n    reaxt_actions::wire_struct!(%s { %s });" % (tin, decl, tin, decl))
        arg = "i"
    else:
        tin, arg = "()", "_"
    prefix = "@reply " if reply else ("@status " if status_mode else "")
    closure = "%s|c, %s: %s| { let _ = &c; %s%s }" % (prefix, arg, tin, pre, body)
    return defs, (tin, tout), closure, []


class Emit:
    """Called by reaxt_gen.render in place of express_gen.emit."""

    def __init__(self, node, ints, none_text, checks=(), fields=None):
        self.node, self.ints, self.none_text, self.checks, self.fields = node, ints, none_text, checks, fields

    def __call__(self, mn, const, path):
        return emit_tree(mn, path, self.node, self.ints, self.none_text, self.checks, self.fields)


def collect(root: str):
    """([(fw, METHOD, path, file)], {(METHOD, path): Emit})."""
    routes, lit = [], {}
    for r in pyweb.routes(root):
        routes.append((r[5], r[0], r[1], r[4]))
        tree = pyweb.TREES.get((r[0], r[1], r[4]))
        if tree and r[3] is not None:
            lit[(r[0], r[1])] = Emit(tree[0], tree[1], "None")
    for m, path, _, tr, rel in perl.routes(root):
        routes.append(("perl", m, path, rel))
        node = perl.NODES.get((m, path, rel))
        if node is not None and tr is not None:
            lit[(m, path)] = Emit(node, (), "", perl.CHECKS.get((m, path, rel), ()), perl.FIELDS.get((m, path, rel)))
    return routes, lit
