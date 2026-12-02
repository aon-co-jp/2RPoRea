"""Translate trivial Express handlers into literal Reaxt action results.

Only a handler whose whole body is one `res.json(<JSON literal>)` / `res.send('<string>')`
(optionally `return`ed, optionally `res.status(200)`) is translated. Anything else stays a 501 TODO.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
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


def _body_result(body: str, req: str, res: str):
    b = body.strip().rstrip(";").strip()
    b = re.sub(r"^return\s+", "", b)
    m = re.match(r"%s\s*\.\s*(?:status\(\s*(\d{3})\s*\)\s*\.\s*)?(json|send)\(" % re.escape(res), b)
    if not m:
        return None
    start = m.end() - 1
    end = _balanced(b, start, "(", ")")
    if end is None or b[end:].strip():
        return None
    arg = b[start + 1:end - 1]
    if req:
        arg = re.sub(r"\b%s\s*\.\s*(params|query)\s*\.\s*(\w+)" % re.escape(req), r'"@@\1:\2"', arg)
    v = _js_literal(arg)
    if v is None:
        return None
    if m.group(2) == "send" and not isinstance(v, str):
        return None
    return Handler(int(m.group(1) or 200), v, m.group(2) == "send")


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
