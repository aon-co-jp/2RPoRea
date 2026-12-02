"""Translate trivial Express handlers into literal Reaxt action results.

Only a handler whose whole body is one `res.json(<JSON literal>)` / `res.send('<string>')`
(optionally `return`ed, optionally `res.status(N)`) is translated. `res.redirect([N,] 'url')` and literal response
headers (`res.set('K','V')`, `res.set({K:'V'})`, `res.header(..)`, `res.setHeader(..)`, as chain links or leading
statements) are translated too. Anything else stays a 501 TODO.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
import os
import re

from .detect import _read, _walk

_ROUTE = re.compile(r"\b(?:app|router)\.(get|post|put|patch|delete)\(\s*['\"`]([^'\"`]+)['\"`]\s*,\s*"
                    r"(?:async\s*)?(?:\(\s*(\w*)\s*,\s*(\w+)\s*(?:,\s*\w+\s*)?\)|(\w+))\s*=>\s*(\{?)", re.S)


@dataclass
class Handler:
    status: int          # status written with res.status(N); 200 when absent
    value: object        # parsed literal (refs to req.params/req.query are "@@params:x" / "@@query:x" strings)
    is_send: bool = False
    redirect: str = ""   # res.redirect target (a string literal); value is None then
    headers: list = field(default_factory=list)   # [(name, value)] literal response headers (Set-Cookie may repeat)
    content_type: str = ""   # res.type(..) kind from the allow list (json/html/text/xml/css/js/csv)
    redirect_parts: list = field(default_factory=list)   # dynamic redirect [("lit", s) | ("param", name) | ("query", name)]; redirect == "" then


def _balanced(text: str, i: int, open_c: str, close_c: str):
    """Index just past the bracket group starting at text[i], skipping string literals; None if unbalanced."""
    depth, q = 0, None
    while i < len(text):
        c = text[i]
        if q:
            if c == "\\":
                i += 1
            elif c == q:
                q = None
        elif c in "'\"`":
            q = c
        elif c == open_c:
            depth += 1
        elif c == close_c:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return None


def _js_literal(src: str):
    """Parse a JS object/array/string/number literal (JSON5-lite). None when it is not a plain literal."""
    s = src.strip()
    if re.search(r"[`$]|\.\.\.|=>|\(|\bfunction\b", s):
        return None
    out, i, q = [], 0, None
    while i < len(s):
        c = s[i]
        if q:
            if c == "\\" and i + 1 < len(s):
                out.append(c + s[i + 1]); i += 2; continue
            if c == q:
                q = None; out.append('"'); i += 1; continue
            out.append('\\"' if (c == '"' and q == "'") else c)
        elif c in "'\"":
            q = c; out.append('"')
        else:
            out.append(c)
        i += 1
    t = "".join(out)
    t = re.sub(r'([{,]\s*)([A-Za-z_]\w*)(\s*:)', r'\1"\2"\3', t)
    t = re.sub(r",(\s*[}\]])", r"\1", t)
    try:
        return json.loads(t)
    except ValueError:
        return None


_HOST_HEADERS = {"content-length", "content-type", "transfer-encoding", "connection"}
_REDIRECT = (301, 302, 303, 307, 308)


def _split_args(arg: str):
    """Split call arguments on top-level commas (outside strings and brackets)."""
    out, depth, q, cur, i = [], 0, None, [], 0
    while i < len(arg):
        c = arg[i]
        if q:
            cur.append(c)
            if c == "\\" and i + 1 < len(arg):
                i += 1; cur.append(arg[i])
            elif c == q:
                q = None
        elif c in "'\"`":
            q = c; cur.append(c)
        elif c in "([{":
            depth += 1; cur.append(c)
        elif c in ")]}":
            depth -= 1; cur.append(c)
        elif c == "," and depth == 0:
            out.append("".join(cur)); cur = []
        else:
            cur.append(c)
        i += 1
    if "".join(cur).strip():
        out.append("".join(cur))
    return out


def _header_pairs(args: list):
    """[(name, value)] from res.set('K','V') / res.set({K:'V'}); None when not plain string literals."""
    if len(args) == 2:
        k, v = _js_literal(args[0]), _js_literal(args[1])
        pairs = [(k, v)] if isinstance(k, str) and isinstance(v, str) else None
    elif len(args) == 1:
        d = _js_literal(args[0])
        pairs = list(d.items()) if isinstance(d, dict) and all(isinstance(x, str) for x in d.values()) else None
    else:
        pairs = None
    if not pairs:
        return None
    for k, v in pairs:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", k) or k.lower() in _HOST_HEADERS or re.search(r"[\r\n\x00]", v):
            return None
    return pairs


_TYPES = {"json": "json", "application/json": "json", "html": "html", "text/html": "html", "text": "text", "txt": "text",
          "text/plain": "text", "xml": "xml", "application/xml": "xml", "text/xml": "xml", "css": "css", "text/css": "css",
          "js": "js", "javascript": "js", "text/javascript": "js", "csv": "csv", "text/csv": "csv"}
_TOKEN = re.compile(r"[A-Za-z0-9!#$%&'*+.^_`|~-]+")
_SAMESITE = {"strict": "Strict", "lax": "Lax", "none": "None"}
_UNRESERVED = re.compile(r"[A-Za-z0-9\-_.!~*'()]")


class SignedCookie(str):
    """A `res.cookie(.., {signed:true})` Set-Cookie header. The signature needs the secret at run time, so the
    generated code builds the value (`s:<v>.<HMAC-SHA256 base64>`, cookie-parser format); str value is a placeholder."""
    name: str
    raw: str
    attrs: str


def _cookie_header(args: list):
    """Set-Cookie value from res.cookie(name, value[, {httpOnly, secure, sameSite, maxAge, path, domain}]); None if unsafe."""
    if len(args) not in (2, 3):
        return None
    name, val = _js_literal(args[0]), _js_literal(args[1])
    if not isinstance(name, str) or not _TOKEN.fullmatch(name) or not isinstance(val, str):
        return None
    opts = _js_literal(args[2]) if len(args) == 3 else {}
    if not isinstance(opts, dict) or set(opts) - {"httpOnly", "secure", "sameSite", "maxAge", "path", "domain", "signed"}:
        return None
    signed = opts.get("signed")
    if signed is not None and not isinstance(signed, bool):
        return None
    enc = "".join(c if _UNRESERVED.fullmatch(c) else "".join("%%%02X" % b for b in c.encode()) for c in val)
    out = ["%s=%s" % (name, enc)]
    d = opts.get("domain")
    if d is not None:
        if not isinstance(d, str) or not re.fullmatch(r"[A-Za-z0-9.-]+", d):
            return None
        out.append("Domain=" + d)
    pth = opts.get("path", "/")
    if not isinstance(pth, str) or not re.fullmatch(r"/[\x21-\x7e]*", pth) or ";" in pth:
        return None
    out.append("Path=" + pth)
    ma = opts.get("maxAge")
    if ma is not None:
        if isinstance(ma, bool) or not isinstance(ma, (int, float)):
            return None
        out.append("Max-Age=%d" % int(ma // 1000))
    for k, attr in (("httpOnly", "HttpOnly"), ("secure", "Secure")):
        v = opts.get(k)
        if v is not None and not isinstance(v, bool):
            return None
        if v:
            out.append(attr)
    ss = opts.get("sameSite")
    if ss is True:
        ss = "strict"
    if ss is not None and ss is not False:
        if not isinstance(ss, str) or ss.lower() not in _SAMESITE:
            return None
        out.append("SameSite=" + _SAMESITE[ss.lower()])
    if signed:
        sc = SignedCookie("%s=<signed>; %s" % (name, "; ".join(out[1:])))
        sc.name, sc.raw, sc.attrs = name, val, "".join("; " + a for a in out[1:])
        return sc
    return "; ".join(out)


def _clear_cookie_header(args: list):
    """Set-Cookie value for res.clearCookie(name[, {path, domain}]) (expired at the epoch, like Express); None if unsafe."""
    if len(args) not in (1, 2):
        return None
    name = _js_literal(args[0])
    if not isinstance(name, str) or not _TOKEN.fullmatch(name):
        return None
    opts = _js_literal(args[1]) if len(args) == 2 else {}
    if not isinstance(opts, dict) or set(opts) - {"path", "domain"}:
        return None
    out = ["%s=" % name]
    d = opts.get("domain")
    if d is not None:
        if not isinstance(d, str) or not re.fullmatch(r"[A-Za-z0-9.-]+", d):
            return None
        out.append("Domain=" + d)
    pth = opts.get("path", "/")
    if not isinstance(pth, str) or not re.fullmatch(r"/[!-~]*", pth) or ";" in pth:
        return None
    out.append("Path=" + pth)
    out.append("Expires=Thu, 01 Jan 1970 00:00:00 GMT")
    return "; ".join(out)


def _split_plus(a: str):
    out, depth, q, cur, i = [], 0, None, [], 0
    while i < len(a):
        c = a[i]
        if q:
            cur.append(c)
            if c == "\\" and i + 1 < len(a):
                i += 1; cur.append(a[i])
            elif c == q:
                q = None
        elif c in "'\"":
            q = c; cur.append(c)
        elif c in "([{":
            depth += 1; cur.append(c)
        elif c in ")]}":
            depth -= 1; cur.append(c)
        elif c == "+" and depth == 0:
            out.append("".join(cur)); cur = []
        else:
            cur.append(c)
        i += 1
    out.append("".join(cur))
    return out


def _redirect_url(arg: str, req: str):
    """Redirect target: a string literal -> str; a template / concatenation with req.params.x -> parts list; else None."""
    lit = _js_literal(arg)
    if isinstance(lit, str):
        return lit
    a = arg.strip()
    if not req:
        return None
    ref = r"%s\s*\.\s*(params|query)\s*\.\s*(\w+)" % re.escape(req)
    parts = []
    if len(a) >= 2 and a[0] == "`" and a[-1] == "`":
        body, i = a[1:-1], 0
        if "`" in body or "\\" in body:
            return None
        for m in re.finditer(r"\$\{\s*%s\s*\}" % ref, body):
            parts += [("lit", body[i:m.start()]), ("param" if m.group(1) == "params" else "query", m.group(2))]
            i = m.end()
        parts.append(("lit", body[i:]))
        if any(k == "lit" and "${" in x for k, x in parts):
            return None
    else:
        for piece in _split_plus(a):
            p = piece.strip()
            m = re.fullmatch(ref, p)
            if m:
                parts.append(("param" if m.group(1) == "params" else "query", m.group(2)))
                continue
            v = _js_literal(p)
            if not isinstance(v, str):
                return None
            parts.append(("lit", v))
    parts = [(k, x) for k, x in parts if not (k == "lit" and x == "")]
    # stay on this site: start with a literal "/" (not "//"); no CR/LF/NUL in literals; at least one param
    if not parts or parts[0][0] != "lit" or not parts[0][1].startswith("/") or parts[0][1].startswith("//"):
        return None
    if any(k == "lit" and re.search(r"[\r\n\x00]", x) for k, x in parts) or not any(k in ("param", "query") for k, _ in parts):
        return None
    return parts


def _body_result(body: str, req: str, res: str):
    b = body.strip().rstrip(";").strip()
    st = {"status": None, "ctype": ""}
    headers = []
    mods = "status|set|header|setHeader|cookie|clearCookie|type|contentType"

    def modifier(name: str, args: list) -> bool:
        if name == "status":
            if len(args) != 1 or not re.fullmatch(r"\s*\d{3}\s*", args[0]):
                return False
            st["status"] = int(args[0])
        elif name == "cookie":
            c = _cookie_header(args)
            if c is None:
                return False
            headers.append(("Set-Cookie", c))
        elif name == "clearCookie":
            c = _clear_cookie_header(args)
            if c is None:
                return False
            headers.append(("Set-Cookie", c))
        elif name in ("type", "contentType"):
            t = _js_literal(args[0]) if len(args) == 1 else None
            if not isinstance(t, str) or t.lower().split(";")[0].strip() not in _TYPES:
                return False
            st["ctype"] = _TYPES[t.lower().split(";")[0].strip()]
        else:
            hp = _header_pairs(args)
            if hp is None:
                return False
            headers.extend(hp)
        return True

    # leading statements: res.set(..); res.status(N); res.cookie(..); res.type(..);
    while True:
        m = re.match(r"%s\s*\.\s*(%s)\(" % (re.escape(res), mods), b)
        if not m:
            break
        end = _balanced(b, m.end() - 1, "(", ")")
        rest = b[end:].lstrip() if end else ""
        if end is None or not rest.startswith(";"):
            break
        if not modifier(m.group(1), _split_args(b[m.end():end - 1])):
            return None
        b = rest[1:].strip()
    b = re.sub(r"^return\s+", "", b)
    m = re.match(r"%s\b" % re.escape(res), b)
    if not m:
        return None
    pos = m.end()
    while True:
        m = re.compile(r"\s*\.\s*(%s|json|send|redirect)\(" % mods).match(b, pos)
        if not m:
            return None
        end = _balanced(b, m.end() - 1, "(", ")")
        if end is None:
            return None
        name, args = m.group(1), _split_args(b[m.end():end - 1])
        pos = end
        if name in mods.split("|"):
            if not modifier(name, args):
                return None
            continue
        if b[pos:].strip():
            return None
        break
    status = st["status"]
    if name == "redirect":
        if len(args) == 2:
            if not re.fullmatch(r"\s*\d{3}\s*", args[0]):
                return None
            status, url = int(args[0]), _redirect_url(args[1], req)
        elif len(args) == 1:
            status, url = status or 302, _redirect_url(args[0], req)
        else:
            return None
        if status not in _REDIRECT or not url:
            return None
        if isinstance(url, list):
            return Handler(status, None, False, "", headers, "", url)
        if re.search(r"[\r\n\x00]", url):
            return None
        return Handler(status, None, False, url, headers)
    arg = ",".join(args)
    if req:
        arg = re.sub(r"\b%s\s*\.\s*(params|query|signedCookies)\s*\.\s*(\w+)" % re.escape(req),
                     lambda m: '"@@%s:%s"' % ("signed" if m.group(1) == "signedCookies" else m.group(1), m.group(2)), arg)
    v = _js_literal(arg)
    if v is None:
        return None
    if name == "send" and not isinstance(v, str):
        return None
    return Handler(status or 200, v, name == "send", "", headers, st["ctype"])


_NEST_CTRL = re.compile(r"@Controller\(\s*['\"`]?([^'\"`)]*)['\"`]?\s*\)")
_NEST_METHOD = re.compile(r"@(Get|Post|Put|Patch|Delete)\(\s*['\"`]?([^'\"`)]*)['\"`]?\s*\)\s*"
                          r"@Redirect\(\s*['\"`]([^'\"`]+)['\"`]\s*(?:,\s*(\d+))?\s*\)")


_NEST_RET = re.compile(r"@(Get|Post|Put|Patch|Delete)\(\s*['\"`]?([^'\"`)]*)['\"`]?\s*\)\s*(?:@HttpCode\(\s*(\d{3})\s*\)\s*)?"
                       r"(?:async\s+)?\w+\s*\(((?:[^()]|\([^()]*\))*)\)\s*(?::\s*[\w<>\[\]]+\s*)?\{\s*return\s+([^;{}]*(?:\{[^{}]*\})?[^;{}]*?)\s*;?\s*\}", re.S)


def nest_results(t: str) -> dict:
    """{(METHOD, path): Handler} for Nest `@Get('x') @Redirect('url', 301)` methods (static redirect only)."""
    out = {}
    c = _NEST_CTRL.search(t)
    if c is None:
        return out
    base = "/" + c.group(1).strip("/")
    for m, path, url, st in _NEST_METHOD.findall(t):
        status = int(st) if st else 302
        if status not in _REDIRECT:
            continue
        full = (base.rstrip("/") + "/" + path.strip("/")).rstrip("/") or "/"
        out[(m.upper(), full)] = Handler(status, None, redirect=url)
    for m, path, code, args, expr in _NEST_RET.findall(t):
        refs = {}
        for kind, key, var in re.findall(r"@(Param|Query|Body)\(\s*['\"](\w+)['\"]\s*\)\s*(\w+)", args):
            refs[var] = '"@@%s:%s"' % ("params" if kind == "Param" else "query", key)
        dtos = re.findall(r"@Body\(\s*\)\s*(\w+)\s*(?::\s*[\w<>\[\]]+)?", args)
        for dv in dtos:  # whole-body dto: only `dto.field` reads are supported (treated like @Body('field'))
            fields = set(re.findall(r"\b%s\.(\w+)" % re.escape(dv), expr))
            if re.search(r"(?<![\w.])%s\b(?!\.)" % re.escape(dv), expr):
                fields = None  # the dto itself is used (spread/return): not supported
            if fields:
                expr = re.sub(r"\b%s\.(\w+)" % re.escape(dv), lambda x: '"@@query:%s"' % x.group(1), expr)
                refs[dv] = None
            else:
                refs = {"__bad__": 1}
        if "__bad__" in refs:
            continue
        for dv in dtos:
            refs.pop(dv, None)
        nargs = len([a for a in re.split(r",(?![^()]*\))", args) if a.strip()])
        if args.strip() and len(refs) + len(dtos) != nargs:
            continue  # other parameter kinds (@Body, @Req, ...) are not supported
        if refs:
            expr = re.sub(r"([{,]\s*)(\w+)(\s*[,}])", lambda x: x.group(1) + x.group(2) + ": " + x.group(2) + x.group(3) if x.group(2) in refs else x.group(0), expr)
            expr = re.sub(r"(?<![\w\"'])(\w+)(?![\w\"']|\s*:)", lambda x: refs.get(x.group(1), x.group(0)), expr)
        v = _js_literal(expr)
        if v is None:
            continue
        status = int(code) if code else (201 if m == "Post" else 200)
        full = (base.rstrip("/") + "/" + path.strip("/")).rstrip("/") or "/"
        out[(m.upper(), full)] = Handler(status, v, is_send=isinstance(v, str))
    return out


def handler_results(root: str) -> dict:
    """{(METHOD, path): Handler} for the Express routes whose handler is a trivial literal response."""
    found = {}
    for p in _walk(root):
        if os.path.splitext(p)[1].lower() not in (".js", ".ts", ".mjs", ".cjs"):
            continue
        t = _read(p)
        found.update(nest_results(t))
        for m in _ROUTE.finditer(t):
            req, res = (m.group(3), m.group(4)) if m.group(4) else ("", m.group(5))
            if not res or (m.group(5) and m.group(5) != "res"):
                continue
            if m.group(6) == "{":
                end = _balanced(t, m.end() - 1, "{", "}")
                body = t[m.end():end - 1] if end else None
            else:
                end = _balanced(t, t.rfind("(", 0, m.start()) if False else m.start() + t[m.start():].index("("), "(", ")")
                body = t[m.end():end - 1] if end else None
            if body is None:
                continue
            r = _body_result(body, req, res)
            if r is not None:
                pth = m.group(2)
                found[(m.group(1).upper(), pth)] = r
    return found
