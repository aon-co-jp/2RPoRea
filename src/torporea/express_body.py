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
    headers: list = field(default_factory=list)   # [(name, value)] literal response headers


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


def _body_result(body: str, req: str, res: str):
    b = body.strip().rstrip(";").strip()
    headers, status = [], None
    # leading statements: res.set(..); res.status(N);
    while True:
        m = re.match(r"%s\s*\.\s*(set|header|setHeader|status)\(" % re.escape(res), b)
        if not m:
            break
        end = _balanced(b, m.end() - 1, "(", ")")
        rest = b[end:].lstrip() if end else ""
        if end is None or not rest.startswith(";"):
            break
        args = _split_args(b[m.end():end - 1])
        if m.group(1) == "status":
            if len(args) != 1 or not re.fullmatch(r"\s*\d{3}\s*", args[0]):
                return None
            status = int(args[0])
        else:
            hp = _header_pairs(args)
            if hp is None:
                return None
            headers += hp
        b = rest[1:].strip()
    b = re.sub(r"^return\s+", "", b)
    m = re.match(r"%s\b" % re.escape(res), b)
    if not m:
        return None
    pos = m.end()
    while True:
        m = re.compile(r"\s*\.\s*(status|set|header|setHeader|json|send|redirect)\(").match(b, pos)
        if not m:
            return None
        end = _balanced(b, m.end() - 1, "(", ")")
        if end is None:
            return None
        name, args = m.group(1), _split_args(b[m.end():end - 1])
        pos = end
        if name in ("status", "set", "header", "setHeader"):
            if name == "status":
                if len(args) != 1 or not re.fullmatch(r"\s*\d{3}\s*", args[0]):
                    return None
                status = int(args[0])
            else:
                hp = _header_pairs(args)
                if hp is None:
                    return None
                headers += hp
            continue
        if b[pos:].strip():
            return None
        break
    if name == "redirect":
        if len(args) == 2:
            if not re.fullmatch(r"\s*\d{3}\s*", args[0]):
                return None
            status, url = int(args[0]), _js_literal(args[1])
        elif len(args) == 1:
            status, url = status or 302, _js_literal(args[0])
        else:
            return None
        if status not in _REDIRECT or not isinstance(url, str) or not url or re.search(r"[\r\n\x00]", url):
            return None
        return Handler(status, None, False, url, headers)
    arg = ",".join(args)
    if req:
        arg = re.sub(r"\b%s\s*\.\s*(params|query)\s*\.\s*(\w+)" % re.escape(req), r'"@@\1:\2"', arg)
    v = _js_literal(arg)
    if v is None:
        return None
    if name == "send" and not isinstance(v, str):
        return None
    return Handler(status or 200, v, name == "send", "", headers)


def handler_results(root: str) -> dict:
    """{(METHOD, path): Handler} for the Express routes whose handler is a trivial literal response."""
    found = {}
    for p in _walk(root):
        if os.path.splitext(p)[1].lower() not in (".js", ".ts", ".mjs", ".cjs"):
            continue
        t = _read(p)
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
