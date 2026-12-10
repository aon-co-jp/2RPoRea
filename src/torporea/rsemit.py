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

    def _q(self, n):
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
        if k == "qopt":
            return "%s.map(serde_json::Value::String).unwrap_or(serde_json::Value::Null)" % self._q(v[1])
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


def response(kind: str, v, status: int, int_params=(), src="query", none_text="None", headers=()):
    """Rust body for one handler. kind: "text" (v = parts) | "json" (v = V) | "abort" (v = message).
    Returns ("raw", code, uses_input)."""
    e = Emitter(src, none_text)
    if kind == "text":
        body = "hyper_compat::html_response(StatusCode::from_u16(%d).unwrap(), %s)" % (status, e.string(v))
    elif kind == "json":
        body = "hyper_compat::json_response(StatusCode::from_u16(%d).unwrap(), &%s)" % (status, e.value(v))
    else:
        body = "hyper_compat::text_response(StatusCode::from_u16(%d).unwrap(), \"text/plain; charset=utf-8\", %s)" % (status, rs(v))
    if headers:
        sets = " ".join("r.headers_mut().insert(%s, %s.parse().unwrap());" % (rs(k.lower()), rs(val)) for k, val in headers)
        body = "{ let mut r = %s; %s r }" % (body, sets)
    pre = []
    for n in int_params:
        # Flask/Bottle int converter: ASCII digits only, otherwise 404
        pre.append("let p_%s: i64 = { let t = %s; if t.is_empty() || !t.bytes().all(|b| b.is_ascii_digit()) { return hyper_compat::text_response(StatusCode::NOT_FOUND, \"text/plain; charset=utf-8\", \"404 Not Found\"); } match t.parse() { Ok(x) => x, Err(_) => return hyper_compat::text_response(StatusCode::NOT_FOUND, \"text/plain; charset=utf-8\", \"404 Not Found\") } };" % (n, e.param(n)))
    if e.uses_q and src == "query":
        pre.append("let q: std::collections::HashMap<String, String> = hyper_compat::query_params(&req).into_iter().collect();")
    return ("raw", " ".join(pre + [body]), e.uses_q and src == "input")
