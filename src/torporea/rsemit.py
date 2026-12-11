"""Shared Rust emitter for dynamic responses (Flask / Bottle / Perl -> RPoem).

Value tree (V):
  ("lit", jsonable)          constant
  ("str", parts)             string built from parts
  ("int", I)                 integer
  ("qopt", name)             query value as a string, or null when absent
  ("dict", [(key, V)])       object (keys in source order)
  ("list", [V])              array
parts: ("lit", s) | ("param", n) | ("int", I) | ("query", (n, default_or_None))
  a None default renders as `none_text` (Python "None", Perl "").
I: ("pint", n) | ("qint", (n, default)) | ("ilit", k) | (op, a, b) with op in + - *

`src` picks where query values come from: "query" (URL query only, like Flask/Bottle) or
"input" (query merged with the body via the generated read_input, like Mojolicious param()).
"""
from __future__ import annotations

import json


def rs(s: str) -> str:
    return json.dumps(s, ensure_ascii=False)


class Emitter:
    def __init__(self, src: str = "query", none_text: str = "None"):
        self.src, self.none_text = src, none_text
        self.uses_q = False
        self.body = set()  # {"form", "json"}
        self.uses_jct = False
        self.hdrs = []  # header names read before the body is taken

    def _h(self, n):
        if n not in self.hdrs:
            self.hdrs.append(n)
        return "h_%s.clone()" % n.replace("-", "_")

    def _jq(self, n):
        # Mojolicious $c->req->json->{k}: the body parsed as JSON whatever the Content-Type
        # (Mojo::Message::json decodes the body; a body that is not a JSON object gives undef)
        self.uses_q = self.uses_jct = True
        return "mj.as_ref().and_then(|m| m.get(%s)).cloned()" % rs(n)

    def _b(self, kind, n):
        """Body value as Option<serde_json::Value>: form (urlencoded) or JSON object."""
        self.body.add(kind)
        return "%s.get(%s).cloned()" % ("bform" if kind == "form" else "bjson", rs(n))

    @staticmethod
    def _txt(opt):
        return "%s.map(|v| match v { serde_json::Value::String(t) => t, o => o.to_string() })" % opt

    def _q(self, n):
        if isinstance(n, tuple):  # ("params", k): Bottle request.params, the form value wins over the query
            k = n[1]
            self.uses_q = True
            return "%s.and_then(|v| match v { serde_json::Value::String(t) => Some(t), _ => None }).or_else(|| q.get(%s).cloned())" % (self._b("form", k), rs(k))
        self.uses_q = True
        if self.src == "input":
            return "input.get(%s).map(|v| match v { serde_json::Value::String(t) => t.clone(), serde_json::Value::Null => String::new(), o => o.to_string() })" % rs(n)
        return "q.get(%s).cloned()" % rs(n)

    def param(self, n):
        # path segment, percent-decoded like Flask/Mojolicious ('+' stays '+')
        return "form_decode(&params.get(%s).unwrap_or(\"\").replace('+', \"%%2B\"))" % rs(n)

    def int_(self, i):
        k = i[0]
        if k == "pint":
            return "p_%s" % i[1]
        if k == "ilit":
            return "(%di64)" % i[1]
        if k == "qint":
            n, d = i[1]
            return "%s.and_then(|v| v.trim().parse::<i64>().ok()).unwrap_or(%di64)" % (self._q(n), d)
        return "(%s).wrapping_%s(%s)" % (self.int_(i[1]), {"+": "add", "-": "sub", "*": "mul"}[k], self.int_(i[2]))

    def string(self, parts):
        out = []
        for k, v in parts:
            if k == "lit":
                out.append("s.push_str(%s);" % rs(v))
            elif k == "param":
                out.append("s.push_str(&%s);" % self.param(v))
            elif k == "int":
                out.append("s.push_str(&%s.to_string());" % self.int_(v))
            elif k == "hdr":
                n, d = v
                out.append("s.push_str(&%s.unwrap_or_else(|| %s.to_string()));" % (self._h(n), rs(self.none_text if d is None else d)))
            elif k == "jq":
                out.append("s.push_str(&%s.unwrap_or_else(|| %s.to_string()));" % (self._txt(self._jq(v[0])), rs(v[1] or "")))
            elif k in ("form", "json"):
                n, d = v
                out.append("s.push_str(&%s.unwrap_or_else(|| %s.to_string()));" % (self._txt(self._b(k, n)), rs(self.none_text if d is None else d)))
            else:
                n, d = v
                out.append("s.push_str(&%s.unwrap_or_else(|| %s.to_string()));" % (self._q(n), rs(self.none_text if d is None else d)))
        return "{ let mut s = String::new(); %s s }" % " ".join(out)

    def value(self, v):
        k = v[0]
        if k == "lit":
            return "serde_json::from_str::<serde_json::Value>(%s).unwrap()" % rs(json.dumps(v[1], ensure_ascii=False))
        if k == "str":
            return "serde_json::Value::String(%s)" % self.string(v[1])
        if k == "int":
            return "serde_json::Value::from(%s)" % self.int_(v[1])
        if k == "hopt":
            return "%s.map(serde_json::Value::String).unwrap_or(serde_json::Value::Null)" % self._h(v[1])
        if k == "jqopt":
            return "%s.unwrap_or(serde_json::Value::Null)" % self._jq(v[1])
        if k == "qopt" and self.src == "input":
            # query/form values are strings; a JSON body keeps its own type (Perl hashes keep numbers)
            self.uses_q = True
            return "input.get(%s).cloned().unwrap_or(serde_json::Value::Null)" % rs(v[1])
        if k == "qopt":
            return "%s.map(serde_json::Value::String).unwrap_or(serde_json::Value::Null)" % self._q(v[1])
        if k == "bval":  # body value as-is, null when absent
            return "%s.unwrap_or(serde_json::Value::Null)" % self._b(v[1], v[2])
        if k == "list":
            return "serde_json::Value::Array(vec![%s])" % ", ".join(self.value(x) for x in v[1])
        ins = " ".join("m.insert(%s.to_string(), %s);" % (rs(kk), self.value(x)) for kk, x in v[1])
        return "{ let mut m = serde_json::Map::new(); %s serde_json::Value::Object(m) }" % ins


def is_const(v) -> bool:
    if v[0] == "lit":
        return True
    if v[0] in ("dict", "list"):
        return all(is_const(x if v[0] == "list" else x[1]) for x in v[1])
    return False


def const(v):
    if v[0] == "lit":
        return v[1]
    if v[0] == "list":
        return [const(x) for x in v[1]]
    return {k: const(x) for k, x in v[1]}


def _cond(e, c):
    k = c[0]
    if k == "not":
        return "!(%s)" % _cond(e, c[1])
    if k in ("and", "or"):
        return "(%s %s %s)" % (_cond(e, c[1]), "&&" if k == "and" else "||", _cond(e, c[2]))
    v = c[1]
    if k == "truthy":
        if v[0] == "int":
            return "(%s != 0)" % e.int_(v[1])
        if v[0] == "qopt":
            return "%s.is_some_and(|t| !t.is_empty())" % e._q(v[1])
        if v[0] == "hopt":
            return "%s.is_some_and(|t| !t.is_empty())" % e._h(v[1])
        if v[0] == "bval":
            # Python truthiness of a JSON value
            return "%s.is_some_and(|x| match x { serde_json::Value::Null => false, serde_json::Value::Bool(b) => b, serde_json::Value::Number(n) => n.as_f64() != Some(0.0), serde_json::Value::String(t) => !t.is_empty(), serde_json::Value::Array(a) => !a.is_empty(), serde_json::Value::Object(o) => !o.is_empty() })" % e._b(v[1], v[2])
        return "!%s.is_empty()" % e.string(v[1])
    # eq / ne against a literal string or int
    lit = c[2]
    if isinstance(lit, int) and not isinstance(lit, bool) and v[0] == "bval":
        # Python `x == 3` for a JSON value: equal numbers (3 or 3.0; bools are not numbers in JSON)
        expr = "%s.is_some_and(|x| x.as_f64() == Some(%d.0))" % (e._b(v[1], v[2]), lit)
    elif isinstance(lit, int) and not isinstance(lit, bool):
        if v[0] != "int":
            raise ValueError("int compare")
        expr = "(%s == %di64)" % (e.int_(v[1]), lit)
    elif v[0] in ("qopt", "hopt") and len(c) > 3 and c[3] == "perl":
        # Perl `eq` / `ne`: undef compares as the empty string
        expr = "(%s.as_deref().unwrap_or(\"\") == %s)" % (e._q(v[1]) if v[0] == "qopt" else e._h(v[1]), rs(lit))
    elif v[0] == "qopt":
        expr = "(%s.as_deref() == Some(%s))" % (e._q(v[1]), rs(lit))
    elif v[0] == "hopt":
        expr = "(%s.as_deref() == Some(%s))" % (e._h(v[1]), rs(lit))
    elif v[0] == "bval":
        expr = "(%s.as_ref().and_then(|x| x.as_str()) == Some(%s))" % (e._b(v[1], v[2]), rs(lit))
    else:
        expr = "(%s == %s)" % (e.string(v[1]), rs(lit))
    return expr if k == "eq" else "!" + expr


def _leaf(e, kind, v, status, headers):
    if kind == "text":
        body = "hyper_compat::html_response(StatusCode::from_u16(%d).unwrap(), %s)" % (status, e.string(v))
    elif kind == "json":
        body = "hyper_compat::json_response(StatusCode::from_u16(%d).unwrap(), &%s)" % (status, e.value(v))
    elif kind == "mime":
        body = "hyper_compat::text_response(StatusCode::from_u16(%d).unwrap(), %s, %s)" % (status, rs(v[0]), e.string(v[1]))
    else:
        body = "hyper_compat::text_response(StatusCode::from_u16(%d).unwrap(), \"text/plain; charset=utf-8\", %s)" % (status, rs(v))
    if headers:
        sets = " ".join("r.headers_mut().insert(%s, %s.parse().unwrap());" % (rs(k.lower()), rs(val)) for k, val in headers)
        body = "{ let mut r = %s; %s r }" % (body, sets)
    return body


def _err(status, msg, hs=()):
    """An early-return plain-text error, with after_request headers when given."""
    r = "hyper_compat::text_response(StatusCode::from_u16(%d).unwrap(), \"text/plain; charset=utf-8\", %s)" % (status, rs(msg))
    if not hs:
        return "return %s;" % r
    sets = " ".join("r.headers_mut().insert(%s, %s.parse().unwrap());" % (rs(k.lower()), rs(v)) for k, v in hs)
    return "{ let mut r = %s; %s return r; }" % (r, sets)


# Reads the body once: `input` as read_input() builds it (query, then a JSON or urlencoded body by Content-Type)
# and `mj`, the body as a JSON object regardless of the Content-Type (for $c->req->json).
_MOJO_BODY = (
    "let jct = req.headers().get(\"content-type\").and_then(|v| v.to_str().ok()).unwrap_or(\"\").to_ascii_lowercase(); "
    "let mut input: std::collections::HashMap<String, serde_json::Value> = hyper_compat::query_params(&req).into_iter().map(|(k, v)| (k, serde_json::Value::String(v))).collect(); "
    "let mbody = { use http_body_util::BodyExt; http_body_util::Limited::new(req.into_body(), 1 << 20).collect().await.map(|c| c.to_bytes()).unwrap_or_default() }; "
    "let mj: Option<serde_json::Map<String, serde_json::Value>> = if jct.starts_with(\"multipart/\") { None } else { match serde_json::from_slice::<serde_json::Value>(&mbody) { Ok(serde_json::Value::Object(m)) => Some(m), _ => None } }; "
    "if jct.starts_with(\"application/json\") { if let Some(m) = &mj { for (k, v) in m { input.insert(k.clone(), v.clone()); } } } "
    "else if jct.starts_with(\"application/x-www-form-urlencoded\") { for kv in String::from_utf8_lossy(&mbody).split('&').filter(|kv| !kv.is_empty()) { let (k, v) = kv.split_once('=').unwrap_or((kv, \"\")); input.insert(form_decode(k), serde_json::Value::String(form_decode(v))); } } "
    "let _ = (&input, &mj);"
)


def _tree(e, node):
    if node[0] == "jguard":
        e.body.add("json")
        msg = {415: "415 Unsupported Media Type", 500: "500 Internal Server Error"}[node[1]]
        hs = node[3] if len(node) > 3 else ()
        return "{ if !bct.starts_with(\"application/json\") { %s } %s }" % (_err(node[1], msg, hs), _tree(e, node[2]))
    if node[0] == "dguard":
        e.uses_q = e.uses_jct = True
        return "{ if !mbody.is_empty() && !jct.starts_with(\"multipart/\") && serde_json::from_slice::<serde_json::Value>(&mbody).is_err() { %s } %s }" % (
            _err(500, "500 Internal Server Error", ()), _tree(e, node[1]))
    if node[0] == "if":
        return "if %s { %s } else { %s }" % (_cond(e, node[1]), _tree(e, node[2]), _tree(e, node[3]))
    return _leaf(e, *node)


_BODY = ("let (bform, bjson, bct): (std::collections::HashMap<String, serde_json::Value>, serde_json::Map<String, serde_json::Value>, String) = { "
         "use http_body_util::BodyExt; "
         "let ct = req.headers().get(\"content-type\").and_then(|v| v.to_str().ok()).unwrap_or(\"\").to_ascii_lowercase(); "
         "let raw = http_body_util::Limited::new(req.into_body(), 1 << 20).collect().await.map(|c| c.to_bytes()).unwrap_or_default(); "
         "let mut f = std::collections::HashMap::new(); let mut j = serde_json::Map::new(); "
         "if ct.starts_with(\"application/x-www-form-urlencoded\") { for kv in String::from_utf8_lossy(&raw).split('&').filter(|kv| !kv.is_empty()) { let (k, v) = kv.split_once('=').unwrap_or((kv, \"\")); f.entry(form_decode(k)).or_insert(serde_json::Value::String(form_decode(v))); } } "
         "else if ct.starts_with(\"application/json\") { if let Ok(serde_json::Value::Object(m)) = serde_json::from_slice::<serde_json::Value>(&raw) { j = m; } } "
         "(f, j, ct) };")


def response(kind, v=None, status=200, int_params=(), src="query", none_text="None", headers=(), json_strict=False, err_headers=(), not_found=None):
    """Rust body for one handler. Either a leaf (kind: "text" | "json" | "abort") or kind == "tree" with v a
    tree of ("if", cond, a, b) / (kind, v, status, headers). Returns ("raw", code, uses_input).
    json_strict: reading JSON body values from a non-JSON request answers 415 (Flask request.get_json())."""
    e = Emitter(src, none_text)
    body = _tree(e, v) if kind == "tree" else _leaf(e, kind, v, status, headers)
    pre = []
    for n in int_params:
        # Flask/Bottle int converter: ASCII digits only, otherwise 404
        # Flask: a failed int converter is a routing 404, answered by @app.errorhandler(404) when there is one
        nf = ("{ return %s; }" % _tree(e, not_found)) if not_found is not None else _err(404, "404 Not Found", err_headers)
        pre.append("let p_%s: i64 = { let t = %s; if t.is_empty() || !t.bytes().all(|b| b.is_ascii_digit()) { %s } match t.parse() { Ok(x) => x, Err(_) => %s } };" % (n, e.param(n), nf, nf))
    if e.uses_q and src == "query":
        pre.append("let q: std::collections::HashMap<String, String> = hyper_compat::query_params(&req).into_iter().collect();")
    if e.body:
        pre.append(_BODY)
        if "json" in e.body and json_strict in (True, "415"):
            pre.append("if !bct.starts_with(\"application/json\") { return hyper_compat::text_response(StatusCode::UNSUPPORTED_MEDIA_TYPE, \"text/plain; charset=utf-8\", \"415 Unsupported Media Type\"); }")
        elif "json" in e.body and json_strict == "500":
            # Bottle: request.json is None for a non-JSON body, so None.get(..) raises -> 500
            pre.append("if !bct.starts_with(\"application/json\") { return hyper_compat::text_response(StatusCode::INTERNAL_SERVER_ERROR, \"text/plain; charset=utf-8\", \"500 Internal Server Error\"); }")
        pre.append("let _ = (&bform, &bjson, &bct);")
    for n in reversed(e.hdrs):
        # request headers are read first, before the body takes the request
        pre.insert(0, "let h_%s: Option<String> = req.headers().get(%s).and_then(|v| v.to_str().ok()).map(|s| s.to_string());" % (n.replace("-", "_"), rs(n)))
    if e.uses_jct:
        # read the content type before read_input() takes the request
        pre.insert(0, _MOJO_BODY)
        return ("raw", " ".join(pre + [body]), False)
    if e.hdrs and e.uses_q and src == "input":
        # headers were read above; take the body only after them
        i = len(e.hdrs)
        return ("raw", " ".join(pre[:i] + ["let input = read_input(req).await;"] + pre[i:] + [body]), False)
    return ("raw", " ".join(pre + [body]), e.uses_q and src == "input")
