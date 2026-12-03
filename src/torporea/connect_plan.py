"""REST -> Connect migration plan.

Lists every REST route that was found as one unary RPC (`POST /<package>.Api/<Method>`) and writes
`CONNECT_PLAN.md` plus `api.proto`. This is a design aid: it does NOT rewrite any server or client code.
"""
from __future__ import annotations

import os
import re

_PARAM = re.compile(r":(\w+)\??|\{(\w+)\??\}|<(?:\w+:)?(\w+)>|\*(\w+)")
_VERB = {"GET": "Get", "POST": "Create", "PUT": "Replace", "PATCH": "Update", "DELETE": "Delete", "ANY": "Call"}


def _camel(s: str) -> str:
    return "".join(w[:1].upper() + w[1:] for w in re.split(r"[^0-9A-Za-z]+", s) if w)


def rpcs(routes) -> list:
    """routes: iterable of (method, path, source). Returns dicts with a unique RPC name per route."""
    out, used = [], set()
    for meth, path, src in routes:
        params = [next(g for g in m.groups() if g) for m in _PARAM.finditer(path)]
        # Versionless: a /v1/ segment never reaches the RPC name
        base = _camel(re.sub(r"(?<![^/])v\d+(?=/|$)", "", _PARAM.sub("", path))) or "Root"
        name = _VERB.get(meth, _camel(meth.lower())) + base
        if params:
            name += "By" + "".join(_camel(p) for p in params)
        n, i = name, 2
        while n in used:
            n, i = name + str(i), i + 1
        used.add(n)
        out.append({"rpc": n, "method": meth, "path": path, "source": src, "params": list(dict.fromkeys(params))})
    return out


def proto(items, package: str = "app") -> str:
    lines = ['syntax = "proto3";', "", "package %s;" % package, "", "service Api {"]
    lines += ["  rpc %s(%sRequest) returns (%sResponse);" % ((r["rpc"],) * 3) for r in items]
    lines.append("}")
    for r in items:
        lines += ["", "// was: %s %s" % (r["method"], r["path"]), "message %sRequest {" % r["rpc"]]
        lines += ["  string %s = %d;" % (p, i) for i, p in enumerate(r["params"], 1)]
        lines += ["}", "message %sResponse {}" % r["rpc"]]
    return "\n".join(lines) + "\n"


def write(out: str, routes, package: str = "app") -> int:
    items = rpcs(routes)
    if not items:
        return 0
    os.makedirs(out, exist_ok=True)
    md = ["# CONNECT_PLAN.md", "",
          "REST -> Connect design plan. No server or client code is rewritten by this file.",
          "Query strings, bodies and response fields are not inferred: add them to `api.proto` by hand.", "",
          "| REST | Connect | source |", "|---|---|---|"]
    md += ["| `%s %s` | `POST /%s.Api/%s` | %s |" % (r["method"], r["path"], package, r["rpc"], r["source"]) for r in items]
    for name, text in (("CONNECT_PLAN.md", "\n".join(md) + "\n"), ("api.proto", proto(items, package))):
        with open(os.path.join(out, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return len(items)
