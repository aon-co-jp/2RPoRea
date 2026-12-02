"""Turn a literal Express handler (see express_body.Handler) into typed Reaxt Rust code.

The JSON literal becomes `reaxt_actions::wire_struct!` structs (bool/i64/f64/String/Vec/nested structs),
`req.params.x` / `req.query.x` become fields of a typed input struct (path params are always inputs;
query values are `Option<String>`). `res.status(4xx/5xx)` becomes `Err(Denied::new(N, msg))`.
A 2xx status other than 200 (e.g. 201) is emitted with `action_status` (needs Reaxt with `method_status`).
`res.redirect(..)` and literal response headers (`res.set(..)`) are emitted with `action_reply` (needs Reaxt with `method_reply`);
`res.redirect(`/u/${req.params.id}`)` (or `'/u/' + req.params.id`) is emitted with the values percent-encoded and the target forced to start with a literal `/`; `res.cookie(..)`, `res.clearCookie(name, {path, domain})` and `res.type(..)` are emitted too, and `res.cookie(n, v, {signed: true})` is emitted as a cookie-parser style `s:<v>.<HMAC-SHA256 base64>` value signed at run time with the secret from the environment variable `COOKIE_SECRET` (never in the code; 500 when unset) and `req.signedCookies.x` in a json/send value reads and verifies it (empty string when absent or tampered); `req.query.x` is allowed in such redirects (value `Option<String>`, empty when absent);
a bare 3xx status without redirect() has no Location, so it is noted and answered with 200, not hidden.
Shapes that cannot be typed (null, empty or mixed arrays, odd keys) return None so the caller falls
back to the plain String literal.
"""
from __future__ import annotations

import json
import re

_KW = set("as break const continue crate else enum extern false fn for if impl in let loop match mod move mut pub ref "
          "return self Self static struct super trait true type unsafe use where while async await dyn abstract become "
          "box do final macro override priv typeof unsized virtual yield try".split())
_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


class _Unsupported(Exception):
    pass


def _ref(v):
    if isinstance(v, str) and v.startswith("@@"):
        kind, _, name = v[2:].partition(":")
        if kind in ("params", "query", "signed") and _IDENT.match(name) and name not in _KW:
            return kind, name
    return None


def _sig(v):
    if isinstance(v, bool):
        return "bool"
    if isinstance(v, int):
        return "i64"
    if isinstance(v, float):
        return "f64"
    if isinstance(v, str):
        r = _ref(v)
        if r:
            return "OS" if r[0] == "query" else "S"  # signed -> String (empty when absent or tampered)
        return "S"
    if isinstance(v, list):
        if not v:
            raise _Unsupported("empty array")
        sigs = [_sig(x) for x in v]
        if any(s != sigs[0] for s in sigs):
            raise _Unsupported("mixed array")
        return ("L", sigs[0])
    if isinstance(v, dict):
        if not v:
            raise _Unsupported("empty object")
        for k in v:
            if not _IDENT.match(k) or k in _KW:
                raise _Unsupported("key " + k)
        return ("D", tuple((k, _sig(x)) for k, x in v.items()))
    raise _Unsupported("null")


def _cap(k: str) -> str:
    return k[:1].upper() + k[1:]


def _type(sig, name: str, defs: list) -> str:
    if sig == "bool":
        return "bool"
    if sig == "i64":
        return "i64"
    if sig == "f64":
        return "f64"
    if sig == "S":
        return "String"
    if sig == "OS":
        return "Option<String>"
    if sig[0] == "L":
        return "Vec<%s>" % _type(sig[1], name + "Item", defs)
    fields = [(k, _type(s, name + _cap(k), defs)) for k, s in sig[1]]
    defs.append("    #[derive(Debug)]\n    #[allow(non_snake_case, dead_code)]\n    struct %s { %s }\n    reaxt_actions::wire_struct!(%s { %s });"
                % (name, ", ".join("%s: %s" % f for f in fields), name, ", ".join("%s: %s" % f for f in fields)))
    return name


def _expr(v, sig, name: str) -> str:
    if sig == "bool":
        return "true" if v else "false"
    if sig == "i64":
        return "%di64" % v
    if sig == "f64":
        t = repr(float(v))
        return (t if ("." in t or "e" in t) else t + ".0") + "f64"
    if sig in ("S", "OS"):
        r = _ref(v)
        if r:
            if r[0] == "signed":
                return 'signed_cookie_value(c, "%s")' % r[1]
            return ("i.%s.clone()" % r[1])
        return "%s.to_string()" % json.dumps(v, ensure_ascii=False)
    if sig[0] == "L":
        return "vec![%s]" % ", ".join(_expr(x, sig[1], name + "Item") for x in v)
    return "%s { %s }" % (name, ", ".join("%s: %s" % (k, _expr(v[k], s, name + _cap(k))) for k, s in sig[1]))


def _collect_refs(v, out: list):
    if isinstance(v, str):
        r = _ref(v)
        if r:
            out.append(r)
    elif isinstance(v, list):
        for x in v:
            _collect_refs(x, out)
    elif isinstance(v, dict):
        for x in v.values():
            _collect_refs(x, out)


def _message(h) -> str:
    v = h.value
    if isinstance(v, dict):
        for k in ("error", "message", "msg"):
            if isinstance(v.get(k), str):
                return v[k]
    if isinstance(v, str):
        return v
    return json.dumps(v, ensure_ascii=False, separators=(",", ":"))


def _hv(v) -> str:
    sc = getattr(v, "raw", None)
    if sc is not None:  # SignedCookie: HMAC at run time with the secret from the environment
        return 'sign_cookie_header(%s, %s, %s)?' % (json.dumps(v.name), json.dumps(v.raw, ensure_ascii=False), json.dumps(v.attrs))
    return json.dumps(v, ensure_ascii=False)


def _hdrs(h) -> str:
    return ('.content_type(%s)' % json.dumps(h.content_type) if h.content_type and not h.redirect and not h.redirect_parts else "") + "".join('.header(%s, %s)' % (json.dumps(k), _hv(v)) for k, v in h.headers)


def emit(mn: str, const: str, path: str, h):
    """(defs, const_decl_types, closure_source, notes) for a literal handler, or None when it needs the String fallback."""
    refs = []
    if h.redirect and h.value is None:
        return [], ("()", "String"), '@reply |_, _: ()| Ok(reaxt_actions::ActionReply::redirect(%d, %s)%s)' % (
            h.status, json.dumps(h.redirect, ensure_ascii=False), _hdrs(h)), []
    if h.redirect_parts:
        names, qnames = [], []
        for k, x in h.redirect_parts:
            if k == "param" and x not in names:
                names.append(x)
            if k == "query" and x not in qnames:
                qnames.append(x)
        in_path = re.findall(r":(\w+)", path)
        if any(n not in in_path or not _IDENT.match(n) or n in _KW for n in names) or any(not _IDENT.match(n) or n in _KW for n in in_path + qnames) or set(qnames) & set(in_path):
            return None  # param not in the route path / name clash: not expressible
        iname = mn + "In"
        decl = ", ".join(["%s: String" % n for n in in_path] + ["%s: Option<String>" % n for n in qnames])
        fmt = "".join("{}" if k in ("param", "query") else x.replace("{", "{{").replace("}", "}}") for k, x in h.redirect_parts)
        argl = "".join(", reaxt::backend::encode_uri_component(&i.%s)" % x if k == "param" else
                       ", reaxt::backend::encode_uri_component(i.%s.as_deref().unwrap_or(\"\"))" % x
                       for k, x in h.redirect_parts if k in ("param", "query"))
        d = "    #[derive(Debug)]\n    struct %s { %s }\n    reaxt_actions::wire_struct!(%s { %s });" % (iname, decl, iname, decl)
        return [d], (iname, "String"), '@reply |_, i: %s| Ok(reaxt_actions::ActionReply::redirect(%d, format!(%s%s))%s)' % (
            iname, h.status, json.dumps(fmt, ensure_ascii=False), argl, _hdrs(h)), []
    _collect_refs(h.value, refs)
    path_params = re.findall(r":(\w+)", path)
    bad = [n for n in path_params if not _IDENT.match(n) or n in _KW]
    if bad:
        return None
    fields = [(n, "String") for n in path_params]
    for kind, name in refs:
        if kind == "query" and name not in dict(fields):
            fields.append((name, "Option<String>"))
        elif kind == "signed":
            pass
        elif kind == "params" and name not in dict(fields):
            return None  # param not in the route path: not expressible
    defs, notes = [], []
    cv = "c" if any(k == "signed" for k, _ in refs) else "_"
    if fields:
        iname = mn + "In"
        decl = ", ".join("%s: %s" % f for f in fields)
        defs.append("    #[derive(Debug)]\n    struct %s { %s }\n    reaxt_actions::wire_struct!(%s { %s });" % (iname, decl, iname, decl))
        tin, arg = iname, "i"
    else:
        tin, arg = "()", "_"
    status = h.status
    if status >= 400:
        msg = _message(h).replace("\\", "\\\\").replace('"', '\\"')
        closure = '|_, %s: %s| Err(reaxt::backend::Denied::new(%d, "%s"))' % ("_i" if fields else "_", tin, status, msg)
        if h.headers:
            notes.append("response headers are dropped on error responses")
        return defs, (tin, "String"), closure, notes
    ok2xx = 200 < status < 300
    if 300 <= status < 400:
        notes.append("status %d cannot be set by a Reaxt action (it answers 200)" % status)
    reply = bool(h.headers or h.content_type)
    pre = "@reply " if reply else ("@status " if ok2xx else "")

    def _ok(body):
        if reply:
            return "Ok(reaxt_actions::ActionReply::status(%d, %s)%s)" % (status, body, _hdrs(h))
        return "Ok((%d, %s))" % (status, body) if ok2xx else "Ok(%s)" % body

    if h.is_send:
        tout = "String"
        if _ref(h.value):
            body = _expr(h.value, "S", mn) if _ref(h.value)[0] in ("params", "signed") else None
            if body is None:
                return None
        else:
            body = "%s.to_string()" % json.dumps(h.value, ensure_ascii=False)
        closure = pre + "|%s, %s: %s| %s" % (cv, "i" if fields else "_", tin, _ok(body))
        return defs, (tin, tout), closure, notes
    try:
        sig = _sig(h.value)
    except _Unsupported:
        return None
    if isinstance(sig, tuple) and sig[0] == "L":
        # a top-level array: wrap nothing, Vec<T> is a valid Wire type
        pass
    out_defs: list = []
    tout = _type(sig, mn + "Out", out_defs)
    defs.extend(out_defs)
    closure = pre + "|%s, %s: %s| %s" % (cv, "i" if fields else "_", tin, _ok(_expr(h.value, sig, mn + "Out")))
    return defs, (tin, tout), closure, notes
