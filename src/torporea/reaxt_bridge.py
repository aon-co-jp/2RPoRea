"""Flask / Bottle / Perl routes -> Reaxt actions (RPoRea), reusing the Express emitter.

Only responses that the Express `Handler` model can express are carried over: literal text, JSON whose
values are constants, a whole route parameter (`@@params:x`) or an optional query value (`@@query:x`,
null when absent), with a literal status and headers. Everything else (branches, bodies, int converters,
string building) stays a 501 TODO action in `reaxt-server`; the RPoem backend keeps the full translation.
"""
from __future__ import annotations

from . import perl, pyweb
from .express_body import Handler


def _json_value(v):
    k = v[0]
    if k == "lit":
        if isinstance(v[1], str) and v[1].startswith("@@"):
            raise ValueError
        return v[1]
    if k == "str" and len(v[1]) == 1 and v[1][0][0] == "param":
        return "@@params:" + v[1][0][1]
    if k == "qopt":
        return "@@query:" + v[1]
    if k == "dict":
        return {kk: _json_value(x) for kk, x in v[1]}
    if k == "list":
        return [_json_value(x) for x in v[1]]
    raise ValueError


def _from_tree(node, ints):
    if ints or node[0] not in ("text", "json", "abort"):
        return None
    if node[0] == "abort":
        return Handler(node[2], node[1], is_send=True)
    kind, v, status, headers = node
    try:
        if kind == "text":
            if not all(k == "lit" for k, _ in v):
                return None
            return Handler(status, "".join(x for _, x in v), is_send=True, headers=list(headers))
        return Handler(status, _json_value(v), headers=list(headers))
    except ValueError:
        return None


def _from_perl(tr):
    status = 200
    if tr and tr[0] == "status":
        status, tr = tr[1], tr[2]
    if not tr:
        return None
    if tr[0] == "text":
        return Handler(status, "".join(x for _, x in tr[1]), is_send=True)
    if tr[0] == "json":
        return Handler(status, tr[1])
    return None


def collect(root: str):
    """([(fw, METHOD, path, file)], {(METHOD, path): Handler})."""
    routes, lit = [], {}
    for r in pyweb.routes(root):
        routes.append((r[5], r[0], r[1], r[4]))
        tree = pyweb.TREES.get((r[0], r[1], r[4]))
        h = _from_tree(*tree) if tree else None
        if h is not None:
            lit[(r[0], r[1])] = h
    for m, path, _, tr, rel in perl.routes(root):
        routes.append(("perl", m, path, rel))
        h = _from_perl(tr)
        if h is not None:
            lit[(m, path)] = h
    return routes, lit
