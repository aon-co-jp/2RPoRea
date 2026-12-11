"""Python minor web frameworks (Flask, Bottle) -> RPoem server.

Routes come from decorators, read with the `ast` module (nothing is imported or run):
  Flask:  @app.route('/p', methods=[...]), @app.get/post/put/patch/delete, @bp.route(...)
  Bottle: @route('/p', method=...), @get/@post/@put/@patch/@delete, @app.route/@app.get ...
Path converters: Flask `<name>`, `<int:name>`, `<string:name>`; Bottle `<name>`, `<name:int>`, `:name`.
Other converters (`path`, `float`, `re`, `uuid`) leave the route 501.

A handler is translated when its body is zero or more `name = EXPR` assignments followed by one
`return EXPR` (or `abort(N)` / `bottle.abort(N, 'msg')`), where EXPR is built from:
  string / number / bool / None literals, f-strings, `+` on strings or ints, `str(x)`, `int`
  arithmetic (+ - *), route parameters, local names, dict / list literals, `jsonify(...)`,
  Flask `request.args.get('k'[, default][, type=int])`, `request.args['k']` is NOT (it 400s),
  Bottle `request.query.get('k'[, default])`, `request.query.k` (default '').
A return value may be a tuple `(body, status)` or `(body, status, {headers})` with literal
headers. A dict/list body is JSON (Flask jsonify / Bottle dict). Anything else answers 501
with a TODO and is listed in MIGRATION.md; nothing is dropped silently.
"""
from __future__ import annotations

import ast
import os
import re

from . import rsemit
from .php import render_main

_METHODS = ("get", "post", "put", "patch", "delete")
NOT_PORTED = []  # notes for MIGRATION.md: code that does not change responses and is not ported
EXC_BASES = {}  # project exception class -> its (single) base class name
NOT_FOUND = [None]
ENDPOINTS = {}  # Flask url_for endpoint -> path, for routes without placeholders  # Flask app-level 404 handler as a response tree (None: none / not translatable)
LOOSE_MARK = "\x00loose"
LOOSE = set()
DFLT_MARK = "\x00dflt%d"
DEFAULTS = []
RD_MARK = "\x00rd%d"
REDIRS = []  # (target path, defaults) for rules that redirect when their values equal another rule's defaults  # Flask route defaults= dicts, referenced from paths by DFLT_MARK  # Flask rules declared with strict_slashes=False (final paths)
TREES = {}  # (METHOD, path, file) -> (response tree, int params), filled by routes() for reaxt_bridge


class _No(Exception):
    pass


def _conv_path(path: str, fw: str):
    """Return (rpoem_path, params, int_params) or raise _No."""
    params, ints = [], []

    def rep(m):
        inner = m.group(1)
        if fw == "flask":
            conv, _, name = inner.rpartition(":")
        else:
            name, _, conv = inner.partition(":")
        conv = conv.strip()
        if conv not in ("", "string", "int"):
            raise _No("converter " + conv)
        params.append(name)
        if conv == "int":
            ints.append(name)
        return ":" + name

    out = re.sub(r"<([^<>]+)>", rep, path)
    for n in re.findall(r"(?<=/):(\w+)", path):  # old Bottle syntax
        params.append(n)
    return out, params, ints


class _Fn:
    def __init__(self, params, ints, fw):
        self.params, self.ints, self.fw, self.env = params, ints, fw, {}
        self.json_alias, self.json_used = set(), False

    # ---- expressions -> rsemit value trees
    def val(self, e):
        if isinstance(e, ast.Constant):
            if isinstance(e.value, (str, int, float, bool)) or e.value is None:
                return ("lit", e.value)
            raise _No("const")
        if isinstance(e, ast.Name):
            if e.id in self.env:
                return self.env[e.id]
            if e.id in self.ints:
                return ("int", ("pint", e.id))
            if e.id in self.params:
                return ("str", [("param", e.id)])
            raise _No("name " + e.id)
        if isinstance(e, ast.Dict):
            items = []
            for k, v in zip(e.keys, e.values):
                if not (isinstance(k, ast.Constant) and isinstance(k.value, str)):
                    raise _No("dict key")
                items.append((k.value, self.val(v)))
            return ("dict", items)
        if isinstance(e, (ast.List, ast.Tuple)) and not isinstance(e, ast.Tuple):
            return ("list", [self.val(x) for x in e.elts])
        if isinstance(e, ast.JoinedStr):
            parts = []
            for p in e.values:
                if isinstance(p, ast.Constant):
                    parts.append(("lit", p.value))
                elif isinstance(p, ast.FormattedValue) and p.conversion == -1 and p.format_spec is None:
                    parts += self.parts(self.val(p.value))
                else:
                    raise _No("fstring format")
            return ("str", parts)
        if isinstance(e, ast.BinOp) and isinstance(e.op, (ast.Add, ast.Sub, ast.Mult)):
            a, b = self.val(e.left), self.val(e.right)
            op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*"}[type(e.op)]
            ia, ib = self.as_int(a), self.as_int(b)
            if ia is not None and ib is not None:
                return ("int", (op, ia, ib))
            if op == "+" and self.is_str(a) and self.is_str(b):
                return ("str", self.parts(a) + self.parts(b))
            raise _No("binop types")
        if isinstance(e, ast.Call):
            return self.call(e)
        if isinstance(e, ast.Attribute):
            # Bottle request.query.k
            if isinstance(e.value, ast.Attribute) and e.value.attr == "query" and _is_request(e.value.value):
                return ("str", [("query", (e.attr, ""))])
        raise _No(type(e).__name__)

    def call(self, e):
        f = e.func
        name = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
        if name == "jsonify" and isinstance(f, ast.Name) or (isinstance(f, ast.Attribute) and f.attr == "jsonify"):
            if e.keywords and not e.args:
                return ("dict", [(k.arg, self.val(k.value)) for k in e.keywords])
            if len(e.args) == 1 and not e.keywords:
                v = self.val(e.args[0])
                return v if v[0] in ("dict", "list") or rsemit.is_const(v) else ("json1", v)
            raise _No("jsonify args")
        if name == "str" and isinstance(f, ast.Name) and len(e.args) == 1:
            v = self.val(e.args[0])
            return ("str", self.parts(v))
        if name == "int" and isinstance(f, ast.Name) and len(e.args) == 1:
            i = self.as_int(self.val(e.args[0]))
            if i is None:
                raise _No("int()")
            return ("int", i)
        if isinstance(f, ast.Attribute) and f.attr == "get" and self._json_obj(f.value):
            # request.get_json().get('k') / request.json.get('k') / data.get('k') where data = request.json
            key = self._key(e)
            if len(e.args) == 1 and not e.keywords:
                return ("bval", "json", key)
            raise _No("json get default")
        if isinstance(f, ast.Attribute) and f.attr == "get" and isinstance(f.value, ast.Attribute) \
                and f.value.attr == "headers" and _is_request(f.value.value):
            # request.headers.get('X-Token'[, 'default']): case-insensitive, as in Werkzeug/Bottle
            key = self._key(e)
            if not re.fullmatch(r"[A-Za-z0-9-]+", key) or e.keywords or len(e.args) > 2:
                raise _No("header key")
            if len(e.args) == 1:
                return ("hopt", key.lower())
            d = e.args[1]
            if isinstance(d, ast.Constant) and isinstance(d.value, str):
                return ("str", [("hdr", (key.lower(), d.value))])
            raise _No("header default")
        if isinstance(f, ast.Attribute) and f.attr == "get" and isinstance(f.value, ast.Attribute) \
                and f.value.attr in ("form", "forms") and _is_request(f.value.value):
            key = self._key(e)
            dflt = e.args[1] if len(e.args) > 1 else None
            if e.keywords or len(e.args) > 2:
                raise _No("form kwargs")
            if dflt is None:
                return ("bval", "form", key)
            if isinstance(dflt, ast.Constant) and isinstance(dflt.value, str):
                return ("str", [("form", (key, dflt.value))])
            raise _No("form default")
        if self.fw == "bottle" and isinstance(f, ast.Attribute) and f.attr == "get" and isinstance(f.value, ast.Attribute) \
                and f.value.attr == "params" and _is_request(f.value.value):
            # Bottle request.params: query then form values; get() returns the last one, so the form wins
            key = self._key(e)
            if e.keywords or len(e.args) > 2:
                raise _No("params kwargs")
            if len(e.args) == 1:
                return ("qopt", ("params", key))
            d = e.args[1]
            if isinstance(d, ast.Constant) and isinstance(d.value, str):
                return ("str", [("query", (("params", key), d.value))])
            raise _No("params default")
        if isinstance(f, ast.Attribute) and f.attr == "get" and isinstance(f.value, ast.Attribute) \
                and f.value.attr in ("args", "query") and _is_request(f.value.value):
            if not e.args or not isinstance(e.args[0], ast.Constant) or not isinstance(e.args[0].value, str):
                raise _No("query key")
            key = e.args[0].value
            kw = {k.arg: k.value for k in e.keywords}
            dflt = e.args[1] if len(e.args) > 1 else kw.pop("default", None)
            typ = kw.pop("type", None)
            if kw or len(e.args) > 2:
                raise _No("query kwargs")
            if typ is not None:
                if not (isinstance(typ, ast.Name) and typ.id == "int"):
                    raise _No("query type")
                if not (isinstance(dflt, ast.Constant) and type(dflt.value) is int):
                    raise _No("int query needs int default")
                return ("int", ("qint", (key, dflt.value)))
            if dflt is None:
                return ("qopt", key)
            if isinstance(dflt, ast.Constant) and isinstance(dflt.value, str):
                return ("str", [("query", (key, dflt.value))])
            raise _No("query default")
        raise _No("call " + str(name))

    def _key(self, e):
        if not e.args or not isinstance(e.args[0], ast.Constant) or not isinstance(e.args[0].value, str):
            raise _No("key")
        return e.args[0].value

    def _json_obj(self, e):
        if isinstance(e, ast.Attribute) and e.attr == "json" and _is_request(e.value):
            self.json_used = True
            return True
        if isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute) and e.func.attr == "get_json" and _is_request(e.func.value) and not e.args:
            self.json_used = True
            return True
        if isinstance(e, ast.Name) and e.id in self.json_alias:
            return True
        return False

    @staticmethod
    def as_int(v):
        if v[0] == "int":
            return v[1]
        if v[0] == "lit" and type(v[1]) is int:
            return ("ilit", v[1])
        return None

    @staticmethod
    def is_str(v):
        return v[0] in ("str", "qopt", "hopt") or (v[0] == "bval" and v[1] == "form") or (v[0] == "lit" and isinstance(v[1], str))

    def parts(self, v):
        k = v[0]
        if k == "str":
            return list(v[1])
        if k == "int":
            return [("int", v[1])]
        if k == "qopt":
            return [("query", (v[1], None))]
        if k == "hopt":
            return [("hdr", (v[1], None))]
        if k == "bval":
            return [(v[1], (v[2], None))]
        if k == "lit":
            x = v[1]
            text = "None" if x is None else ("True" if x else "False") if isinstance(x, bool) else str(x)
            return [("lit", text)]
        raise _No("not a scalar")

    # ---- statements
    def body(self, stmts):
        stmts = [s for s in stmts if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str))]
        return self.block(stmts)

    def block(self, stmts):
        """Returns a response tree: ("if", cond, a, b) or (kind, v, status, headers)."""
        if not stmts:
            if getattr(self, "allow_next", False):
                return ("next",)  # a before_request hook that returns None: the view runs
            raise _No("falls through (returns None)")
        s, rest = stmts[0], stmts[1:]
        if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name):
            if self._json_obj(s.value):
                self.json_alias.add(s.targets[0].id)
                return self.block(rest)
            self.env[s.targets[0].id] = self.val(s.value)
            return self.block(rest)
        if isinstance(s, ast.If):
            cond = self.cond(s.test)
            saved = dict(self.env)
            a = self.block(list(s.body) + ([] if _ends(s.body) else rest))
            self.env = dict(saved)
            b = self.block(list(s.orelse) + ([] if s.orelse and _ends(s.orelse) else rest)) if s.orelse else self.block(rest)
            self.env = saved
            return ("if", cond, a, b)
        if rest:
            if isinstance(s, (ast.Return, ast.Expr)) and _ends([s]):
                raise _No("unreachable code")
            raise _No("statement " + type(s).__name__)
        return self.final(s)

    def cond(self, c):
        if isinstance(c, ast.UnaryOp) and isinstance(c.op, ast.Not):
            return ("not", self.cond(c.operand))
        if isinstance(c, ast.BoolOp):
            op = "and" if isinstance(c.op, ast.And) else "or"
            out = self.cond(c.values[0])
            for x in c.values[1:]:
                out = (op, out, self.cond(x))
            return out
        if isinstance(c, ast.Compare) and len(c.ops) == 1 and isinstance(c.ops[0], (ast.Eq, ast.NotEq)):
            r = c.comparators[0]
            if not (isinstance(r, ast.Constant) and (isinstance(r.value, str) or type(r.value) is int)):
                raise _No("compare rhs")
            v = self.val(c.left)
            if isinstance(r.value, str) and not self.is_str(v) and v[0] != "bval":
                raise _No("compare types")
            if type(r.value) is int and v[0] != "int" and v[:2] != ("bval", "json"):
                raise _No("compare types")
            return ("eq" if isinstance(c.ops[0], ast.Eq) else "ne", v, r.value)
        v = self.val(c)
        if v[0] in ("str", "qopt", "int", "bval", "hopt"):
            return ("truthy", v)
        raise _No("condition")

    def final(self, last):
        if isinstance(last, ast.Raise) and last.exc is not None and last.cause is None:
            # raise X / raise X('msg'): Werkzeug HTTP exceptions are abort(N); others go to errorhandler(X)
            ex = last.exc.func if isinstance(last.exc, ast.Call) else last.exc
            name = ex.id if isinstance(ex, ast.Name) else ex.attr if isinstance(ex, ast.Attribute) else None
            if name in _HTTP_EXC:
                code = _HTTP_EXC[name]
                return ("abort", _REASON.get(code, "Error"), code, [])
            if name and re.fullmatch(r"[A-Z]\w*", name):
                a = last.exc.args if isinstance(last.exc, ast.Call) else []
                msg = a[0].value if len(a) == 1 and isinstance(a[0], ast.Constant) and isinstance(a[0].value, str) else \
                    ("" if not a and not (isinstance(last.exc, ast.Call) and last.exc.keywords) else None)
                return ("raise", name, msg)  # msg None: str(e) is not known
            raise _No("raise")
        if isinstance(last, ast.Expr) and isinstance(last.value, ast.Call):
            return self.abort(last.value)
        if not isinstance(last, ast.Return) or last.value is None:
            raise _No("no return")
        r = last.value
        if isinstance(r, ast.Call) and _fname(r) == "abort":
            return self.abort(r)
        if self.fw == "flask" and isinstance(r, ast.Call) and isinstance(r.func, ast.Name) and r.func.id == "make_response" \
                and 1 <= len(r.args) <= 3 and not r.keywords:
            # Flask make_response(body[, status][, headers]) answers like the tuple form
            r = r.args[0] if len(r.args) == 1 else ast.Tuple(elts=list(r.args), ctx=ast.Load())
        if self.fw == "flask" and isinstance(r, ast.Call) and isinstance(r.func, ast.Name) and r.func.id == "redirect":
            return self.redirect(r)
        if self.fw == "flask" and isinstance(r, ast.Call) and isinstance(r.func, ast.Name) and r.func.id == "Response":
            return self.response_obj(r)
        status, headers = 200, []
        if isinstance(r, ast.Tuple):
            if not 2 <= len(r.elts) <= 3:
                raise _No("tuple")
            st = r.elts[1]
            if not (isinstance(st, ast.Constant) and type(st.value) is int and 100 <= st.value <= 599):
                raise _No("status")
            status = st.value
            if len(r.elts) == 3:
                h = r.elts[2]
                if not isinstance(h, ast.Dict):
                    raise _No("headers")
                for k, v in zip(h.keys, h.values):
                    if not (isinstance(k, ast.Constant) and isinstance(v, ast.Constant) and isinstance(k.value, str) and isinstance(v.value, str)) \
                            or not re.fullmatch(r"[A-Za-z0-9-]+", k.value) or re.search(r"[\r\n]", v.value) \
                            or k.value.lower() in ("content-length", "content-type", "transfer-encoding"):
                        raise _No("header")
                    headers.append((k.value, v.value))
            r = r.elts[0]
        v = self.val(r)
        if v[0] == "json1":
            return ("json", self.order(v[1]), status, headers)
        if v[0] in ("dict", "list"):
            return ("json", self.order(v), status, headers)
        if self.is_str(v) and v[0] not in ("qopt", "bval", "hopt"):
            return ("text", self.parts(v), status, headers)
        if v[0] in ("qopt", "bval", "hopt"):
            raise _No("may return None")
        raise _No("non-str return")  # Flask raises TypeError for int returns

    def redirect(self, c):
        """Flask redirect('/path' | url_for('endpoint')[, code]): Location only (Werkzeug's HTML body is not copied)."""
        if not 1 <= len(c.args) <= 2 or c.keywords:
            raise _No("redirect")
        a = c.args[0]
        if isinstance(a, ast.Call) and isinstance(a.func, ast.Name) and a.func.id == "url_for" and len(a.args) == 1 \
                and not a.keywords and isinstance(a.args[0], ast.Constant) and a.args[0].value in ENDPOINTS:
            url = ENDPOINTS[a.args[0].value]
        elif isinstance(a, ast.Constant) and isinstance(a.value, str) and a.value.startswith("/") and not a.value.startswith("//"):
            url = a.value
        else:
            raise _No("redirect target")
        code = 302
        if len(c.args) == 2:
            k = c.args[1]
            if not (isinstance(k, ast.Constant) and k.value in (301, 302, 303, 307, 308)):
                raise _No("redirect code")
            code = k.value
        if re.search(r"[\r\n\s]", url):
            raise _No("redirect target")
        return ("text", [], code, [("Location", url)])

    def response_obj(self, c):
        """Flask Response(str[, status][, mimetype=|content_type=][, status=]); text/* mimetypes get charset=utf-8."""
        if not 1 <= len(c.args) <= 2:
            raise _No("Response")
        kw = {k.arg: k.value for k in c.keywords}
        st = c.args[1] if len(c.args) == 2 else kw.pop("status", None)
        status = 200
        if st is not None:
            if not (isinstance(st, ast.Constant) and type(st.value) is int and 100 <= st.value <= 599):
                raise _No("status")
            status = st.value
        ct = None
        if "mimetype" in kw:
            m = kw.pop("mimetype")
            if not (isinstance(m, ast.Constant) and isinstance(m.value, str)):
                raise _No("mimetype")
            ct = m.value + ("; charset=utf-8" if m.value.startswith("text/") else "")
        elif "content_type" in kw:
            m = kw.pop("content_type")
            if not (isinstance(m, ast.Constant) and isinstance(m.value, str)):
                raise _No("content_type")
            ct = m.value
        if kw or (ct is not None and not re.fullmatch(r"[\w.+-]+/[\w.+-]+(; ?charset=[\w-]+)?", ct)):
            raise _No("Response arguments")
        v = self.val(c.args[0])
        if not self.is_str(v) or v[0] in ("qopt", "bval", "hopt"):
            raise _No("Response body")
        if ct is None:
            return ("text", self.parts(v), status, [])
        return ("mime", (ct, self.parts(v)), status, [])

    def order(self, v):
        """Flask's JSON provider sorts keys; Bottle (json.dumps) keeps source order."""
        if self.fw != "flask":
            return v
        if v[0] == "dict":
            return ("dict", sorted(((k, self.order(x)) for k, x in v[1]), key=lambda kv: kv[0]))
        if v[0] == "list":
            return ("list", [self.order(x) for x in v[1]])
        if v[0] == "lit" and isinstance(v[1], (dict, list)):
            import json as _j
            return ("lit", _j.loads(_j.dumps(v[1], sort_keys=True)))
        return v

    def abort(self, c):
        if _fname(c) != "abort" or not c.args or not isinstance(c.args[0], ast.Constant) or type(c.args[0].value) is not int:
            raise _No("call statement")
        code = c.args[0].value
        msg = c.args[1].value if len(c.args) > 1 and isinstance(c.args[1], ast.Constant) and isinstance(c.args[1].value, str) else _REASON.get(code, "Error")
        return ("abort", msg, code, [])


_HTTP_EXC = {"BadRequest": 400, "Unauthorized": 401, "Forbidden": 403, "NotFound": 404, "MethodNotAllowed": 405,
             "Conflict": 409, "Gone": 410, "UnprocessableEntity": 422, "InternalServerError": 500, "ServiceUnavailable": 503}
_REASON = {400: "Bad Request", 401: "Unauthorized", 403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed",
           409: "Conflict", 410: "Gone", 418: "I'm a teapot", 422: "Unprocessable Entity", 500: "Internal Server Error", 503: "Service Unavailable"}


def _ends(stmts):
    s = stmts[-1] if stmts else None
    return isinstance(s, ast.Return) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and _fname(s.value) == "abort") or isinstance(s, ast.Raise)


def _fname(c):
    f = c.func
    return f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None


def _is_request(e):
    return (isinstance(e, ast.Name) and e.id == "request") or (isinstance(e, ast.Attribute) and e.attr == "request")


def _framework(src: str):
    if re.search(r"^\s*(from|import)\s+flask\b", src, re.M):
        return "flask"
    if re.search(r"^\s*(from|import)\s+bottle\b", src, re.M):
        return "bottle"
    return None


class _Subst(ast.NodeTransformer):
    def __init__(self, vals):
        self.vals = vals

    def visit_Name(self, n):
        if isinstance(n.ctx, ast.Load) and n.id in self.vals:
            return ast.copy_location(ast.Constant(self.vals[n.id]), n)
        return n


def _with_defaults(fn, vals):
    """Flask `defaults={'k': V}`: the view gets k=V for this rule, so k is replaced by the literal V in a copy
    of the function (k is dropped from its parameters). Non-literal defaults give an untranslatable body (501)."""
    import copy
    f = copy.deepcopy(fn)
    if vals is None:
        f.body = [ast.Return(ast.Call(func=ast.Name("non_literal_defaults", ast.Load()), args=[], keywords=[]))]
        return f
    if any(isinstance(n, ast.Name) and n.id in vals and not isinstance(n.ctx, ast.Load) for n in ast.walk(f)):
        f.body = [ast.Return(ast.Call(func=ast.Name("default_reassigned", ast.Load()), args=[], keywords=[]))]
        return f
    f.args.args = [a for a in f.args.args if a.arg not in vals]
    f.body = [_Subst(vals).visit(st) for st in f.body]
    return f


def _decorated(fn, fw):
    """Yield (methods, path) for each route decorator."""
    for d in fn.decorator_list:
        if not isinstance(d, ast.Call) or not d.args or not isinstance(d.args[0], ast.Constant) or not isinstance(d.args[0].value, str):
            continue
        name = _fname(d)
        path = d.args[0].value
        kw = {k.arg: k.value for k in d.keywords}
        if fw == "flask" and isinstance(kw.get("strict_slashes"), ast.Constant) and kw["strict_slashes"].value is False:
            path += LOOSE_MARK  # strict_slashes=False: both '/p' and '/p/' are served
        if fw == "flask" and "defaults" in kw:
            dv = kw["defaults"]
            if isinstance(dv, ast.Dict) and all(isinstance(k, ast.Constant) and isinstance(k.value, str)
                                                 and isinstance(v, ast.Constant) for k, v in zip(dv.keys, dv.values)):
                DEFAULTS.append({k.value: v.value for k, v in zip(dv.keys, dv.values)})
            else:
                DEFAULTS.append(None)  # not literal: the route answers 501
            path += DFLT_MARK % (len(DEFAULTS) - 1)
        if name in _METHODS:
            yield [name.upper()], path
        elif name == "route":
            m = kw.get("methods") or kw.get("method")
            if m is None and len(d.args) > 1:
                m = d.args[1]
            if m is None:
                yield ["GET"], path
            elif isinstance(m, ast.Constant) and isinstance(m.value, str):
                yield [m.value.upper()], path
            elif isinstance(m, (ast.List, ast.Tuple)) and all(isinstance(x, ast.Constant) for x in m.elts):
                yield [x.value.upper() for x in m.elts], path


def _str_kw(call, name):
    for k in call.keywords:
        if k.arg == name and isinstance(k.value, ast.Constant) and isinstance(k.value.value, str):
            return k.value.value
    return None


def _join(prefix, rule):
    # Flask Blueprint: url_prefix.rstrip("/") + "/" + rule.lstrip("/")
    if not prefix:
        return rule
    return prefix.rstrip("/") + "/" + rule.lstrip("/") if rule else prefix


def _splice(hook, view):
    """Put the view's tree where the hook falls through (returns None)."""
    if hook[0] == "if":
        return ("if", hook[1], _splice(hook[2], view), _splice(hook[3], view))
    if hook[0] == "jguard":
        return ("jguard", hook[1], _splice(hook[2], view)) + tuple(hook[3:])
    return view if hook == ("next",) else hook


def _after_headers(fn, fw):
    """Literal response headers set by an after_request hook:
    Flask `resp.headers['K'] = 'v'` / `resp.headers.set('K', 'v')` then `return resp`;
    Bottle `response.set_header('K', 'v')` / `response.headers['K'] = 'v'`."""
    stmts = [s for s in fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    arg = fn.args.args[0].arg if fn.args.args else None
    if fw == "flask":
        if not (stmts and isinstance(stmts[-1], ast.Return) and isinstance(stmts[-1].value, ast.Name) and stmts[-1].value.id == arg):
            raise _No("must return the response")
        stmts = stmts[:-1]
    target = arg if fw == "flask" else "response"
    out = []
    for s in stmts:
        k = v = None
        if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Subscript):
            sub = s.targets[0]
            if isinstance(sub.value, ast.Attribute) and sub.value.attr == "headers" and isinstance(sub.value.value, ast.Name) and sub.value.value.id == target:
                k, v = sub.slice, s.value
        elif isinstance(s, ast.Expr) and isinstance(s.value, ast.Call) and isinstance(s.value.func, ast.Attribute) and len(s.value.args) == 2:
            f = s.value.func
            if (f.attr == "set" and isinstance(f.value, ast.Attribute) and f.value.attr == "headers" and isinstance(f.value.value, ast.Name) and f.value.value.id == target) \
                    or (f.attr == "set_header" and isinstance(f.value, ast.Name) and f.value.id == target):
                k, v = s.value.args
        if not (isinstance(k, ast.Constant) and isinstance(v, ast.Constant) and isinstance(k.value, str) and isinstance(v.value, str)) \
                or not re.fullmatch(r"[A-Za-z0-9-]+", k.value) or re.search(r"[\r\n]", v.value) \
                or k.value.lower() in ("content-length", "content-type", "transfer-encoding"):
            raise _No("statement")
        out.append((k.value, v.value))
    return out


def _with_headers(node, hs):
    if node[0] == "if":
        return ("if", node[1], _with_headers(node[2], hs), _with_headers(node[3], hs))
    if node[0] == "jguard":
        return ("jguard", node[1], _with_headers(node[2], hs), list(hs))
    kind, v, status, own = node
    keep = [(k, x) for k, x in own if k.lower() not in {a.lower() for a, _ in hs}]
    return (kind, v, status, keep + list(hs))


def _ok_headers(node, hs):
    """Headers on the leaves a returning callback produces (not on abort leaves)."""
    if node[0] == "if":
        return ("if", node[1], _ok_headers(node[2], hs), _ok_headers(node[3], hs))
    if node[0] == "jguard":
        return ("jguard", node[1], _ok_headers(node[2], hs)) + tuple(node[3:])
    if node[0] in ("abort", "raise"):
        return node
    return _with_headers(node, hs)


def _hook_tree_strict(fn, fw):
    return _Fn([], [], fw).body(list(fn.body))


def _hook_tree(fn, fw):
    fx = _Fn([], [], fw)
    fx.allow_next = True
    return fx.body(list(fn.body))


def _bind_exc(h, node):
    """The handler's body with its exception argument's known attributes replaced by constants:
    abort(N, msg) -> e.code N, e.description msg, e.name reason, str(e) "N Reason: msg";
    raise X('m') -> str(e) 'm'. Any other use of the argument stays a name the translator rejects (501)."""
    import copy
    body = copy.deepcopy(list(h.body))
    if not h.args.args:
        return body
    arg = h.args.args[0].arg
    if node[0] == "abort":
        code, msg = node[2], node[1]
        reason = _REASON.get(code, "Error")
        known = {"code": code, "name": reason}
        text = None
        if msg != reason:  # abort(N, 'msg'); without a message Werkzeug's own default description applies (not copied)
            known["description"] = msg
            text = "%d %s: %s" % (code, reason, msg)
    else:
        known, text = {}, node[2] if len(node) > 2 else None

    class T(ast.NodeTransformer):
        def visit_Attribute(self, n):
            if isinstance(n.value, ast.Name) and n.value.id == arg and n.attr in known:
                return ast.copy_location(ast.Constant(known[n.attr]), n)
            return self.generic_visit(n)

        def visit_Call(self, n):
            if isinstance(n.func, ast.Name) and n.func.id == "str" and len(n.args) == 1 and not n.keywords \
                    and isinstance(n.args[0], ast.Name) and n.args[0].id == arg and text is not None:
                return ast.copy_location(ast.Constant(text), n)
            return self.generic_visit(n)
    return [ast.fix_missing_locations(T().visit(s)) for s in body]


def _handle_errors(node, handlers, fw):
    """Flask @errorhandler(N): an abort(N) leaf answers with the handler's response instead."""
    if node[0] == "if":
        return ("if", node[1], _handle_errors(node[2], handlers, fw), _handle_errors(node[3], handlers, fw))
    if node[0] == "jguard":
        return ("jguard", node[1], _handle_errors(node[2], handlers, fw)) + tuple(node[3:])
    h = None
    if node[0] == "abort":
        # Flask looks up the status code, then the exception class (Werkzeug's NotFound, ..., HTTPException)
        h = handlers.get(node[2]) or handlers.get({v: k for k, v in _HTTP_EXC.items()}.get(node[2])) \
            or handlers.get("HTTPException") or handlers.get("Exception")  # a generic handler also gets HTTP errors
    elif node[0] == "raise":
        # walk the class's bases as declared in the project; Flask picks the nearest handled class
        name, seen = node[1], set()
        while name and name not in seen and handlers.get(name) is None:
            seen.add(name)
            name = EXC_BASES.get(name)
        h = handlers.get(name) if name else None
        if h is None:
            if node[1] not in EXC_BASES:
                # a builtin (ValueError, KeyError, ...): its base classes are not modelled here
                others = [k for k in handlers if isinstance(k, str) and k not in ("Exception", "HTTPException") and k not in _HTTP_EXC
                          and k not in EXC_BASES]
                if others:
                    raise _No("raise %s: may match a handler for a base class (%s)" % (node[1], ", ".join(others)))
            h = handlers.get("Exception")
        if h is None:
            return ("abort", "Internal Server Error", 500, [])  # unhandled exception: Flask answers 500
    if h is not None:
        try:
            fx = _Fn([], [], fw)
            return fx.body(_bind_exc(h, node))
        except _No as e:
            raise _No("errorhandler %s: %s" % (h.name, e))
    return node


def _with_default_redirect(tr, rd, ints):
    """Werkzeug: when the values matched by this rule equal another rule's defaults, answer 308 to that rule
    (query kept). Int converters compare as integers (`/page/01` equals 1), others as the percent-decoded segment."""
    target, vals = rd
    conds = []
    for k, v in vals.items():
        if k in ints and isinstance(v, int) and not isinstance(v, bool):
            conds.append("params.get(%s).filter(|t| !t.is_empty() && t.bytes().all(|b| b.is_ascii_digit())).and_then(|t| t.parse::<i64>().ok()) == Some(%d)" % (_rs(k), v))
        elif isinstance(v, str):
            # Werkzeug decodes the path before converting, so compare the percent-decoded segment ('+' kept)
            conds.append("params.get(%s).map(|t| form_decode(&t.replace('+', \"%%2B\"))).as_deref() == Some(%s)" % (_rs(k), _rs(v)))
        else:
            return tr
    loc = ("{ let loc = match req.uri().query() { Some(q) => format!(\"{}?{}\", %s, q), None => %s.to_string() }; "
           "let mut r = hyper_compat::text_response(StatusCode::PERMANENT_REDIRECT, \"text/plain; charset=utf-8\", \"\"); "
           "r.headers_mut().insert(\"location\", loc.parse().unwrap()); return r; }") % (_rs(target), _rs(target))
    return ("raw", "if %s %s " % (" && ".join(conds), loc) + tr[1], tr[2])


def _rs(x):
    return '"' + x.replace("\\", "\\\\").replace('"', '\\"') + '"'


def _translate(fn, methods, path, fw, rel, out, hooks=(), errors=None):
    dm = re.search(r"\x00dflt(\d+)", path)
    if dm:
        path = path[:dm.start()] + path[dm.end():]
        fn = _with_defaults(fn, DEFAULTS[int(dm.group(1))])
    rd = re.search(r"\x00rd(\d+)", path)
    if rd:
        path = path[:rd.start()] + path[rd.end():]
        rd = REDIRS[int(rd.group(1))]
    if path.endswith(LOOSE_MARK):
        path = path[:-len(LOOSE_MARK)]
        LOOSE.add(path)
    tr, why = None, ""
    try:
        for kind, h in hooks:
            if kind == "bad":  # a Bottle plugin that cannot be translated wraps this route
                raise _No("plugin %s not ported" % h)
        rp, params, ints = _conv_path(path, fw)
        fx = _Fn(params, ints, fw)
        body = list(fn.body)
        node_ = fx.body(body)
        fx_err = []
        if fx.json_used:
            # Flask get_json() -> 415 / Bottle None.get() -> 500 for a non-JSON body, checked where the view runs
            # (after any before_request hook), not before
            node_ = ("jguard", 415 if fw == "flask" else 500, node_)
        for kind, h in reversed([x for x in hooks if x[0] == "before"]):  # app hooks first, then blueprint, then the view
            try:
                node_ = _splice(_hook_tree(h, fw), node_)
            except _No as e:
                raise _No("before_request hook %s: %s" % (h.name, e))
        # a plugin's code after `callback(...)` runs only when the callback returned (an abort skips it);
        # inner plugins finish first, so the outermost's header value wins
        padd = []
        for kind, h in reversed([x for x in hooks if x[0] == "pafter"]):
            try:
                padd += _after_headers(h, fw)
            except _No as e:
                raise _No("plugin %s: %s" % (h.name, e))
        if padd:
            node_ = _ok_headers(node_, padd)
        node_ = _handle_errors(node_, errors or {}, fw)
        added = []
        for kind, h in reversed([x for x in hooks if x[0] == "after"]):  # Flask runs after_request in reverse order
            try:
                added += _after_headers(h, fw)
            except _No as e:
                raise _No("after_request hook %s: %s" % (h.name, e))
        if added:
            node_ = _with_headers(node_, added)
        fx_err = added
        for m in methods:
            TREES[(m, rp, rel)] = (node_, ints)
        if node_[0] == "json" and rsemit.is_const(node_[1]) and node_[2] == 200 and not node_[3] and not ints:
            tr = ("json", rsemit.const(node_[1]))
        else:
            tr = rsemit.response("tree", node_, 200, ints, "query", "None", (), json_strict=False, err_headers=fx_err, not_found=NOT_FOUND[0] if fw == "flask" else None)
        if rd and "<" not in rd[0]:
            tr = _with_default_redirect(tr if tr[0] == "raw" else rsemit.response("tree", node_, 200, ints, "query", "None", (), json_strict=False, err_headers=fx_err), rd, ints)
    except (_No, ValueError) as e:
        rp = re.sub(r"<(?:\w+:)?(\w+)(?::\w+)?>", r":\1", path)
        params = re.findall(r":(\w+)", rp)
        why = str(e)
    for m in methods:
        if m in ("GET", "POST", "PUT", "PATCH", "DELETE"):
            out.append((m, rp, params, tr, rel, fw, why))


def routes(root: str) -> list:
    """[(METHOD, path, params, tr_or_None, rel, framework, reason)].

    Flask Blueprints: `bp = Blueprint(.., url_prefix='/p')` and `app.register_blueprint(bp, url_prefix='/q')`
    (the registration wins) prefix the routes declared with `@bp.…`. Class views: `class V(MethodView)` with
    get/post/put/patch/delete methods, registered by `<app|bp>.add_url_rule('/p', view_func=V.as_view('n'))`."""
    files = []
    for d, dirs, fnames in os.walk(root):
        dirs[:] = [x for x in dirs if x not in (".git", "venv", ".venv", "__pycache__", "node_modules")]
        for fn in sorted(fnames):
            if not fn.endswith(".py"):
                continue
            p = os.path.join(d, fn)
            src = open(p, encoding="utf-8", errors="replace").read()
            fw = _framework(src)
            if not fw:
                continue
            try:
                tree = ast.parse(src)
            except SyntaxError:
                continue
            files.append((os.path.relpath(p, root).replace("\\", "/"), fw, tree))
    prefix, views, fw_of = {}, {}, {}
    for _, fw, tree in files:  # blueprint prefixes and class views across all files (matched by name)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)                     and isinstance(node.value, ast.Call) and _fname(node.value) == "Blueprint":
                prefix.setdefault(node.targets[0].id, _str_kw(node.value, "url_prefix") or "")
            if isinstance(node, ast.ClassDef) and any(_name(b) == "MethodView" for b in node.bases):
                views[node.name] = node
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                    and isinstance(node.value, ast.Call) and _fname(node.value) in ("Flask", "Blueprint", "Bottle"):
                fw_of[node.targets[0].id] = fw
    merged = {}  # Bottle: child app name -> parent that merged it
    bp_parent = {}  # Flask: blueprint -> the app or blueprint it is registered on
    hooks = {}  # owner name (None: Bottle's default app) -> [("before" | "after", function)]
    bp_names = set()
    for _, fw, tree in files:
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                    and isinstance(node.value, ast.Call) and _fname(node.value) == "Blueprint":
                bp_names.add(node.targets[0].id)
            if isinstance(node, ast.Call) and _fname(node) == "register_blueprint" and node.args and isinstance(node.args[0], ast.Name):
                p = _str_kw(node, "url_prefix")
                if p is not None:
                    prefix[node.args[0].id] = p
                # Flask 2.0+: bp.register_blueprint(child) nests child under bp (its prefix, hooks and handlers)
                if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                    bp_parent[node.args[0].id] = node.func.value.id
            # Bottle: parent.mount('/p', child) serves child's routes under /p (child keeps its own hooks)
            if fw == "bottle" and isinstance(node, ast.Call) and _fname(node) == "mount" and len(node.args) == 2 \
                    and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str) and isinstance(node.args[1], ast.Name):
                prefix[node.args[1].id] = node.args[0].value.rstrip("/")
            # Bottle: parent.merge(child) copies child's routes as they are (no prefix); the parent handles them,
            # so the parent's hooks run, not the child's
            if fw == "bottle" and isinstance(node, ast.Call) and _fname(node) == "merge" and len(node.args) == 1 \
                    and isinstance(node.args[0], ast.Name) and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                merged[node.args[0].id] = node.func.value.id
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    # Flask: @app.before_request / @bp.after_request
                    if fw == "flask" and isinstance(d, ast.Attribute) and d.attr in ("before_request", "after_request") and isinstance(d.value, ast.Name):
                        hooks.setdefault(d.value.id, []).append((d.attr.split("_")[0], node))
                    # Bottle: @hook('before_request') / @app.hook('after_request')
                    if fw == "bottle" and isinstance(d, ast.Call) and _fname(d) == "hook" and d.args \
                            and isinstance(d.args[0], ast.Constant) and d.args[0].value in ("before_request", "after_request"):
                        owner = d.func.value.id if isinstance(d.func, ast.Attribute) and isinstance(d.func.value, ast.Name) else None
                        hooks.setdefault(owner, []).append((d.args[0].value.split("_")[0], node))
    plugins, installed, plugin_names = {}, {}, {}

    def pname(a):
        # an instance `P()` of a project class plugin is that plugin; anything else is named by its source text
        if isinstance(a, ast.Call) and isinstance(a.func, ast.Name) and not a.args and not a.keywords:
            return a.func.id
        if isinstance(a, ast.Constant) and isinstance(a.value, str):
            return plugin_names.get(a.value, a.value)  # skip='name' matches the plugin's `name` attribute
        return a.id if isinstance(a, ast.Name) else ast.unparse(a)
    for _, fw, tree in files:
        if fw != "bottle":
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                plugins[node.name] = _plugin(node)
            if isinstance(node, ast.ClassDef):
                pl, nm = _class_plugin(node)
                plugins[node.name] = pl
                if nm:
                    plugin_names[nm] = node.name
        for node in ast.walk(tree):
            # Bottle: app.install(plugin) / module install(plugin) (the default app)
            if isinstance(node, ast.Call) and _fname(node) == "install" and len(node.args) == 1:
                o = node.func.value.id if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) else None
                a = node.args[0]
                installed.setdefault(o, []).append(pname(a))

    def plugin_hooks(owner, d):
        """Bottle wraps a callback with the app's installed plugins, then the route's apply= list; the first
        installed is the outermost, so its code runs first and its after-part last."""
        kw = {k.arg: k.value for k in getattr(d, "keywords", [])}
        names = list(installed.get(owner, []))
        ap = kw.get("apply")
        if ap is not None:
            items = ap.elts if isinstance(ap, (ast.List, ast.Tuple)) else [ap]
            names += [pname(x) for x in items]
        sk = kw.get("skip")  # skips installed and applied plugins alike
        if isinstance(sk, ast.Constant) and sk.value is True:
            names = []
        elif sk is not None:
            items = sk.elts if isinstance(sk, (ast.List, ast.Tuple)) else [sk]
            drop = {pname(x) for x in items}
            names = [n for n in names if n not in drop]
        out = []
        for n in names:
            pl = plugins.get(n)
            if pl is None:
                return [("bad", n)]
            out += pl
        return out
    def chain(o):  # o and the blueprints it is nested in, innermost first
        out = [o]
        while out[-1] in bp_parent and bp_parent[out[-1]] in bp_names and bp_parent[out[-1]] not in out:
            out.append(bp_parent[out[-1]])
        return out
    own = dict(prefix)
    for b in list(bp_names):
        c = chain(b)
        if len(c) > 1:
            prefix[b] = "".join(own.get(x, "").rstrip("/") for x in reversed(c[1:])) + own.get(b, "")
    app_hooks = [h for o, hs in hooks.items() if o not in bp_names and fw_of.get(o) == "flask" for h in hs]

    NOT_PORTED.clear()
    for rel, fw, tree in files:
        if fw != "flask":
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    if isinstance(d, ast.Attribute) and d.attr in ("teardown_request", "teardown_appcontext"):
                        body = [s for s in node.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
                        if all(isinstance(s, ast.Pass) for s in body):
                            continue  # nothing to do
                        # runs after the response is built and cannot change it (Flask ignores its return value);
                        # its side effects (closing DB sessions, logging, ...) need a hand port
                        NOT_PORTED.append("`@%s` `%s` (%s, line %d): side effects only, not ported; the responses are unchanged"
                                          % (d.attr, node.name, rel, node.lineno))
    EXC_BASES.clear()
    for _, fw, tree in files:
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef) and len(node.bases) == 1 and _name(node.bases[0]):
                EXC_BASES[node.name] = _name(node.bases[0])
    errs = {}  # owner -> {status: handler}; app_errorhandler / app-level handlers apply everywhere
    for _, fw, tree in files:
        if fw != "flask":
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ("errorhandler", "app_errorhandler") \
                            and isinstance(d.func.value, ast.Name) and len(d.args) == 1:
                        a = d.args[0]
                        key = a.value if isinstance(a, ast.Constant) and type(a.value) is int else _name(a)
                        if key is None:
                            continue
                        o = None if d.func.attr == "app_errorhandler" or d.func.value.id not in bp_names else d.func.value.id
                        errs.setdefault(o, {})[key] = node

    def errors_for(owner):
        e = dict(errs.get(None, {}))
        if owner in bp_names:
            for b in reversed(chain(owner)):  # outer blueprints first, the route's own blueprint wins
                e.update(errs.get(b, {}))
        return e

    def hooks_for(owner):
        if fw_of.get(owner) == "flask" or owner in bp_names:
            return app_hooks + ([h for b in reversed(chain(owner)) for h in hooks.get(b, [])] if owner in bp_names else [])
        while owner in merged:
            owner = merged[owner]
        # Bottle: the decorated app's hooks; module-level @hook(...) belongs to the default app (owner None)
        return hooks.get(owner, []) + ([] if owner in fw_of else hooks.get(None, []))
    NOT_FOUND[0] = None
    LOOSE.clear()
    DEFAULTS.clear()
    REDIRS.clear()
    if 404 in errs.get(None, {}):
        # Flask runs before_request hooks, then raises the routing 404, which the app's handler answers;
        # after_request hooks still add their headers
        try:
            nf = _hook_tree_strict(errs[None][404], "flask")
            for kind, h in reversed([x for x in app_hooks if x[0] == "before"]):
                nf = _splice(_hook_tree(h, "flask"), nf)
            hs = []
            for kind, h in reversed([x for x in app_hooks if x[0] == "after"]):
                hs += _after_headers(h, "flask")
            NOT_FOUND[0] = _with_headers(nf, hs) if hs else nf
        except _No:
            NOT_FOUND[0] = None
    ENDPOINTS.clear()
    bp_label = {}
    for _, fw, tree in files:
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                    and isinstance(node.value, ast.Call) and _fname(node.value) == "Blueprint" and node.value.args \
                    and isinstance(node.value.args[0], ast.Constant) and isinstance(node.value.args[0].value, str):
                bp_label[node.targets[0].id] = node.value.args[0].value
    for _, fw, tree in files:
        if fw != "flask":
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in node.decorator_list:
                    owner = d.func.value.id if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and isinstance(d.func.value, ast.Name) else None
                    fake = type("F", (), {"decorator_list": [d]})
                    for _m, path in _decorated(fake, fw):
                        full = _join(prefix.get(owner, ""), path)
                        if "<" in full:
                            continue
                        ep = node.name
                        if owner in bp_names:  # nested blueprints: outer.inner.view
                            ep = ".".join(bp_label.get(b, b) for b in reversed(chain(owner))) + "." + ep
                        ENDPOINTS.setdefault(ep, full)
    out = []
    funcs = {rel: {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))} for rel, _, tree in files}
    for rel, fw, tree in files:
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                rules = []
                for d in node.decorator_list:
                    owner = d.func.value.id if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and isinstance(d.func.value, ast.Name) else None
                    fake = type("F", (), {"decorator_list": [d]})
                    for methods, path in _decorated(fake, fw):
                        rules.append((d, owner, methods, path))
                # Werkzeug: a rule whose arguments equal another rule's defaults keys (same view) redirects with
                # 308 to that rule when the matched values equal the defaults (`/users/page/1` -> `/users/`)
                dflt = []
                for d, owner, methods, path in rules:
                    dm = re.search(r"\x00dflt(\d+)", path)
                    if dm and DEFAULTS[int(dm.group(1))]:
                        dflt.append((_join(prefix.get(owner, ""), path[:dm.start()]).replace(LOOSE_MARK, ""), DEFAULTS[int(dm.group(1))]))
                for d, owner, methods, path in rules:
                    if fw == "flask" and "\x00dflt" not in path:
                        args = set(re.findall(r"<(?:\w+:)?(\w+)(?::\w+)?>", path))
                        hit = next((x for x in dflt if args and set(x[1]) == args), None)
                        if hit:
                            REDIRS.append(hit)
                            path += RD_MARK % (len(REDIRS) - 1)
                    extra = plugin_hooks(owner, d) if fw == "bottle" else []
                    _translate(node, methods, _join(prefix.get(owner, ""), path), fw, rel, out, hooks_for(owner) + extra, errors_for(owner))
            if fw == "bottle" and isinstance(node, ast.Call) and _fname(node) in ("route",) + _METHODS:
                # Bottle app.route('/p', 'GET', view) / app.get('/p', callback=view): a route without a decorator
                cb = next((k.value for k in node.keywords if k.arg == "callback"), None)
                if cb is None and _fname(node) == "route" and len(node.args) > 2:
                    cb = node.args[2]
                if isinstance(cb, ast.Name) and cb.id in funcs.get(rel, {}):
                    owner = node.func.value.id if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) else None
                    fake = type("F", (), {"decorator_list": [node]})
                    for methods, path in _decorated(fake, fw):
                        _translate(funcs[rel][cb.id], methods, _join(prefix.get(owner, ""), path), fw, rel, out,
                                   hooks_for(owner) + plugin_hooks(owner, node), errors_for(owner))
            if isinstance(node, ast.Call) and _fname(node) == "add_url_rule" and node.args                     and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                vf = next((k.value for k in node.keywords if k.arg == "view_func"), node.args[2] if len(node.args) > 2 else None)
                cls = vf.func.value.id if isinstance(vf, ast.Call) and isinstance(vf.func, ast.Attribute) and vf.func.attr == "as_view" and isinstance(vf.func.value, ast.Name) else None
                owner = node.func.value.id if isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name) else None
                if cls in views:
                    path = _join(prefix.get(owner, ""), node.args[0].value)
                    for m in views[cls].body:
                        if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)) and m.name in _METHODS:
                            _translate(m, [m.name.upper()], path, fw, rel, out, hooks_for(owner), errors_for(owner))
                elif fw == "flask" and isinstance(vf, ast.Name) and vf.id in funcs.get(rel, {}):
                    # app.add_url_rule('/p', 'endpoint', view, methods=[...]): a plain view function (GET by default)
                    ms = next((k.value for k in node.keywords if k.arg == "methods"), None)
                    if ms is None:
                        methods = ["GET"]
                    elif isinstance(ms, (ast.List, ast.Tuple)) and all(isinstance(x, ast.Constant) and isinstance(x.value, str) for x in ms.elts):
                        methods = [x.value.upper() for x in ms.elts]
                    else:
                        continue
                    _translate(funcs[rel][vf.id], methods, _join(prefix.get(owner, ""), node.args[0].value), fw, rel, out, hooks_for(owner), errors_for(owner))
    # Werkzeug answers the bare form of a rule ending in '/' with 308: emitted in write() (router strict mode)
    return out


def _plugin(fn):
    """A Bottle function plugin `def p(callback): [@wraps(callback)] def w(*a, **ka): PRE; return callback(*a, **ka)`
    (or `rv = callback(*a, **ka); POST; return rv`) as [("before", PRE), ("after", POST)]. PRE is translated like a
    before_request hook, POST like a Bottle after_request hook. Anything else: None (routes it wraps answer 501)."""
    from types import SimpleNamespace as NS
    if len(fn.args.args) != 1:
        return [("bad", fn.name)]
    cb = fn.args.args[0].arg
    body = [s for s in fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
    if len(body) != 2 or not isinstance(body[0], ast.FunctionDef) or not isinstance(body[1], ast.Return) \
            or _name(body[1].value) != body[0].name or isinstance(body[1].value, ast.Attribute):
        return [("bad", fn.name)]
    w = body[0]
    if any(not (isinstance(x, ast.Call) and _fname(x) == "wraps") for x in w.decorator_list):
        return [("bad", fn.name)]
    st = [s for s in w.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]

    def is_cb(e):
        return isinstance(e, ast.Call) and isinstance(e.func, ast.Name) and e.func.id == cb
    i = next((k for k, x in enumerate(st) if (isinstance(x, ast.Return) and is_cb(x.value))
              or (isinstance(x, ast.Assign) and is_cb(x.value))), None)
    if i is None or any(isinstance(n, ast.Name) and n.id == cb for x in st[:i] for n in ast.walk(x)):
        return [("bad", fn.name)]
    pre, post = st[:i], []
    if isinstance(st[i], ast.Assign):
        t = st[i].targets
        if len(t) != 1 or not isinstance(t[0], ast.Name) or not st[i + 1:] or not isinstance(st[-1], ast.Return) \
                or _name(st[-1].value) != t[0].id or isinstance(st[-1].value, ast.Attribute):
            return [("bad", fn.name)]
        post = st[i + 1:-1]
    elif st[i + 1:]:
        return [("bad", fn.name)]
    out = []
    if pre:
        out.append(("before", NS(body=pre, name=fn.name, args=w.args)))
    if post:
        out.append(("pafter", NS(body=post, name=fn.name, args=ast.arguments(posonlyargs=[], args=[], kwonlyargs=[], kw_defaults=[], defaults=[]))))
    return out


def _class_plugin(cls):
    """A Bottle class plugin (`name`, `api = 2`, `apply(self, callback, route)` returning a wrapper) whose
    wrapper has the function-plugin shape and uses neither `self` nor `route`; `setup`/`close` may only be
    empty and `__init__` may take no arguments. Returns (hooks or a "bad" marker, the plugin's name string)."""
    nm, ap, bad = None, None, [("bad", cls.name)]
    for st in cls.body:
        if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name) \
                and isinstance(st.value, ast.Constant):
            if st.targets[0].id == "name" and isinstance(st.value.value, str):
                nm = st.value.value
            elif st.targets[0].id == "api" and st.value.value != 2:
                return bad, nm
        elif isinstance(st, ast.FunctionDef):
            body = [x for x in st.body if not (isinstance(x, ast.Expr) and isinstance(x.value, ast.Constant))]
            if st.name == "apply":
                ap = st
            elif st.name in ("setup", "close", "__init__"):
                if st.name == "__init__" and len(st.args.args) != 1:
                    return bad, nm
                if not all(isinstance(x, ast.Pass) for x in body):
                    return bad, nm
            else:
                return bad, nm
        elif not (isinstance(st, ast.Expr) and isinstance(st.value, ast.Constant)) and not isinstance(st, ast.Pass):
            return bad, nm
    if ap is None or len(ap.args.args) != 3:
        return bad, nm
    self_, cb, route = (a.arg for a in ap.args.args)
    if any(isinstance(n, ast.Name) and n.id in (self_, route) for x in ap.body for n in ast.walk(x)):
        return bad, nm
    fake = ast.FunctionDef(name=cls.name, args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=cb)], kwonlyargs=[], kw_defaults=[], defaults=[]),
                           body=ap.body, decorator_list=[])
    return _plugin(fake), nm


def _name(e):
    return e.id if isinstance(e, ast.Name) else e.attr if isinstance(e, ast.Attribute) else None


_REDIRECT_SLASH = ("{ let loc = match req.uri().query() { Some(q) => format!(\"{}/?{}\", req.uri().path(), q), None => format!(\"{}/\", req.uri().path()) }; "
                   "let mut r = hyper_compat::text_response(StatusCode::PERMANENT_REDIRECT, \"text/plain; charset=utf-8\", \"\"); "
                   "r.headers_mut().insert(\"location\", loc.parse().unwrap()); r }")


def write(root: str, out: str, rpoem_path: str = "F:/RPoem") -> dict:
    rts = routes(root)
    rp = os.path.abspath(rpoem_path).replace("\\", "/")
    os.makedirs(os.path.join(out, "src"), exist_ok=True)
    nf = NOT_FOUND[0]
    nf_tr = rsemit.response("tree", nf, 200, (), "query", "None", (), json_strict=False) if nf is not None else None
    extra_rt = [("GET", "/__rporea_not_found__", [], nf_tr, "")] if nf_tr is not None else []
    slash_rt = []
    if any(r[5] == "flask" for r in rts):
        # Werkzeug: a rule ending in '/' answers its bare form with 308 to the slash form (query kept);
        # strict_slashes=False serves both; a rule without the slash does not match '/p/' (router strict mode)
        loose = {re.sub(r"<(?:\w+:)?(\w+)(?::\w+)?>", r":\1", x) for x in LOOSE}
        have = {(r[0], r[1]) for r in rts}
        for r in rts:
            if r[5] != "flask" or len(r[1]) < 2 or not r[1].endswith("/") or (r[0], r[1][:-1]) in have:
                continue
            bare = r[1][:-1]
            if r[1] in loose:
                slash_rt.append((r[0], bare, r[2], r[3], r[4]))
            else:
                slash_rt.append((r[0], bare, r[2], ("raw", _REDIRECT_SLASH, False), r[4]))
            have.add((r[0], bare))
    main = render_main([r[:5] for r in rts] + slash_rt + extra_rt, laravel=False)
    if extra_rt:
        # serve the app's 404 handler for unmatched paths of any method (Router::not_found; 405 stays the router's)
        m = re.search(r'\s*\.at\("/__rporea_not_found__", get\((h\d+)\(\)\)\)', main)
        main = main.replace(m.group(0), "", 1)
        main = main.replace("/// GET /__rporea_not_found__ <-", "/// Flask @app.errorhandler(404): router fallback <-", 1)
        old = "Server::new(TcpListener::bind(([127, 0, 0, 1], port))).run(app).await"
        assert old in main
        main = main.replace(old, "open_runo_poem_compat::hyper_compat::serve(app.build().not_found(%s()), std::net::SocketAddr::from(([127, 0, 0, 1], port))).await" % m.group(1), 1)
    if any(r[5] == "flask" for r in rts):
        old = "Server::new(TcpListener::bind(([127, 0, 0, 1], port))).run(app).await"
        if old in main:
            main = main.replace(old, "open_runo_poem_compat::hyper_compat::serve(app.build(), std::net::SocketAddr::from(([127, 0, 0, 1], port))).await", 1)
        main = main.replace("serve(app.build()", "serve(app.build().strict_slashes(true)", 1)
    main = main.replace("PHP(Laravel)", "Python(Flask/Bottle)").replace("(Laravel)", "(Flask/Bottle)").replace("unwrap_or(3002)", "unwrap_or(3004)")
    # Bottle serialises with json.dumps (source key order); Flask sorts keys, which is serde_json's default
    sj = '{ version = "1", features = ["preserve_order"] }' if any(r[5] == "bottle" for r in rts) else '"1"'
    extra = "".join('%s = "%s"\n' % (c, v) for c, v, mark in
                    (("getrandom", "0.2", "getrandom::"), ("http-body-util", "0.1", "http_body_util::")) if mark in main)
    with open(os.path.join(out, "Cargo.toml"), "w", encoding="utf-8", newline="\n") as f:
        f.write('[package]\nname = "pyweb-ported"\nversion = "0.1.0"\nedition = "2021"\n\n[workspace]\n\n[dependencies]\n'
                'open-runo-poem-compat = { path = "%s/crates/open-runo-poem-compat" }\n'
                'open-runo-poem-compat-macro = { path = "%s/crates/open-runo-poem-compat-macro" }\n'
                '%sserde_json = %s\ntokio = { version = "1", features = ["rt-multi-thread", "macros", "net"] }\n' % (rp, rp, extra, sj))
    with open(os.path.join(out, "src", "main.rs"), "w", encoding="utf-8", newline="\n") as f:
        f.write(main)
    done = sum(1 for r in rts if r[3] is not None)
    return {"routes": len(rts), "translated": done, "todo": len(rts) - done,
            "patch": sum(1 for r in rts if r[0] == "PATCH"),
            "untranslated": [(r[0], r[1], r[4], r[6]) for r in rts if r[3] is None],
            "not_ported": list(NOT_PORTED)}
