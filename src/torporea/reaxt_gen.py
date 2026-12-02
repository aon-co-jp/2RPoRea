"""Emit a Reaxt (Rust) server scaffold from the route inventory.

Every route becomes a Connect action whose handler returns HTTP 501 with a TODO naming the
original route and file. Business logic is NOT ported; this only fixes the shape of the Reaxt app.
GET routes get a `Get` prefix so Reaxt exposes them as queries.
"""
from __future__ import annotations

import json
import os
import re


def _method_name(m: str, path: str) -> str:
    words = re.findall(r"[A-Za-z0-9]+", path.replace(":", " By "))
    body = "".join(w[:1].upper() + w[1:] for w in words) or "Root"
    prefix = {"GET": "Get", "POST": "", "PUT": "Put", "PATCH": "Patch", "DELETE": "Delete"}.get(m, "")
    return prefix + body


def page_file(route: str) -> str:
    """Reaxt `pages/` convention file name for a route: /blog/:slug -> blog/[slug].rs."""
    r = route.strip("/")
    if not r:
        return "index.rs"
    parts = []
    for seg in r.split("/"):
        if seg.startswith(":"):
            seg = "[" + seg[1:] + "]"
        elif seg.startswith("*"):
            seg = "[..." + seg[1:] + "]"
        parts.append(seg)
    return "/".join(parts) + ".rs"


def _component_text(src_root: str, ref: str):
    """Source of a page file, or of the file defining component `Name` for a `file#Name` reference."""
    rel, _, comp = ref.partition("#")
    if not comp:
        try:
            return open(os.path.join(src_root, rel), encoding="utf-8", errors="replace").read()
        except OSError:
            return None
    pat = re.compile(r"(?:function\s+%s\b|(?:const|let|var)\s+%s\s*=)" % (comp, comp))
    for d, dirs, files in os.walk(src_root):
        dirs[:] = [x for x in dirs if x not in ("node_modules", ".git", "target", "dist", "build")]
        for fn in files:
            if fn.endswith((".jsx", ".tsx", ".js", ".ts")):
                try:
                    tx = open(os.path.join(d, fn), encoding="utf-8", errors="replace").read()
                except OSError:
                    continue
                if pat.search(tx):
                    return tx
    return None


def _route_regex(path: str):
    parts = [("[^/]+" if re.match(r"[:*]\w*", seg) else re.escape(seg)) for seg in path.strip("/").split("/")]
    return re.compile("^/" + "/".join(parts) + "$")


def match_fetch(meth: str, url: str, action_names: list):
    """Action name for a fetch URL: exact method+path, else the same path with a leading /api stripped."""
    path = url.split("?", 1)[0]
    cands = [path] + ([path[4:] or "/"] if path.startswith("/api") else [])
    for c in cands:
        for (m, rpath, name) in action_names:
            if m == meth and _route_regex(rpath).match(c):
                return name
    return None


def render(routes: list, name: str = "ported-app", pages: list = (), src_root: str = "") -> str:
    seen, consts, regs, names, defs = set(), [], [], [], []
    literal = {}
    if src_root:
        from .express_body import handler_results
        literal = handler_results(src_root)
    for fw, m, path, f in routes:
        mn = _method_name(m, path)
        i = 2
        base = mn
        while mn in seen:
            mn = f"{base}{i}"; i += 1
        seen.add(mn)
        names.append((m, path, mn))
        c = re.sub(r"(?<!^)(?=[A-Z])", "_", mn).upper()
        tin, tout = "()", "String"
        msg = f"TODO: port {m} {path} from {f} ({fw})".replace('"', "'")
        em = None
        if fw == "express" and (m, path) in literal:
            from .express_gen import emit
            em = emit(mn, c, path, literal[(m, path)])
        if em:
            edefs, (tin, tout), closure, enotes = em
            defs.extend(edefs)
            note = "; ".join(enotes)
            act = "action"
            if closure.startswith("@reply "):
                act, closure = "action_reply", closure[len("@reply "):]
            elif closure.startswith("@status "):
                act, closure = "action_status", closure[len("@status "):]
            regs.append(f'                .{act}(&{c}, {closure})  // ported: literal response of {m} {path}' + (f" ({note})" if note else ""))
        elif fw == "express" and (m, path) in literal and literal[(m, path)].status < 400 and not literal[(m, path)].headers and not literal[(m, path)].redirect and not literal[(m, path)].redirect_parts and not literal[(m, path)].content_type and "@@" not in json.dumps(literal[(m, path)].value):
            h = literal[(m, path)]
            lit = h.value if h.is_send else json.dumps(h.value, ensure_ascii=False, separators=(",", ":"))
            regs.append(f'                .action(&{c}, |_, _: ()| Ok({json.dumps(lit, ensure_ascii=False)}.to_string()))  // ported: literal response (untyped JSON string) of {m} {path}')
        else:
            regs.append(f'                .action(&{c}, |_, _: ()| Err(reaxt::backend::Denied::new(501, "{msg}")))')
        consts.append(f'    const {c}: reaxt_actions::Action<{tin}, {tout}> = reaxt_actions::Action::new("app.v1.Routes", "{mn}");')
    pg = []
    for route, f in pages:
        fetched = []
        msg = f"TODO: port page {route} from {f}".replace('"', "'")
        body = None
        if src_root:
            from .jsx import convert_file, unported
            text = _component_text(src_root, f)
            if text is not None:
                body = convert_file(text, resolve=lambda c: _component_text(src_root, "#" + c))
                notes = unported(text)
                from .jsx import fetch_calls
                for fm, fu in fetch_calls(text):
                    act = match_fetch(fm, fu, names)
                    if act:
                        notes = [n for n in notes if not n.startswith("data fetching")]
                        notes.append(f"{fm} {fu} -> Reaxt action app.v1.Routes/{act} (call it instead of fetch)")
                        fetched.append(f"        // page {route}: {fm} {fu} maps to action app.v1.Routes/{act}")
                    else:
                        notes.append(f"{fm} {fu}: no matching route in inventory (add an action)")
                        fetched.append(f"        // page {route}: {fm} {fu} has no matching route in the inventory")
                if notes:
                    msg += " | not ported: " + "; ".join(notes).replace('"', "'")
        pg.extend(fetched)
        if body:
            pg.append(f'        .page("{page_file(route)}", reaxt::RenderMode::SsrHydrate, |_| reaxt::react::VNode::element("main").attr("data-todo", "{msg}").child({body}).build())')
            continue
        pg.append(f'        .page("{page_file(route)}", reaxt::RenderMode::SsrHydrate, |_| reaxt::react::VNode::element("main").child(reaxt::react::VNode::text("{msg}")).build())')
    return ('//! Generated by 2rporea. Every handler is a 501 stub: the business logic is NOT ported.\n'
            'fn main() {\n    use reaxt::app::App;\n    use reaxt_actions::ModuleActions;\n    use std::sync::Arc;\n\n'
            + ("\n".join(defs) + "\n" if defs else "") + "\n".join(consts) + '\n    let port = std::env::args().nth(1).unwrap_or_else(|| "8080".into());\n'
            f'    let app = App::new("{name}")\n        .global_guard(reaxt_actions::csrf_guard)\n'
            '        .module(\n            reaxt::backend::Module::new()\n' + "\n".join(regs) + '\n        )\n' + ("\n".join(pg) + "\n" if pg else "") + '        .finish();\n'
            '    let l = std::net::TcpListener::bind(format!("127.0.0.1:{port}")).expect("bind");\n'
            '    reaxt::server::serve(Arc::new(app), l);\n}\n')


def write(out: str, routes: list, reaxt_path: str = "../Reaxt", name: str = "ported-app", pages: list = (), src_root: str = "") -> str:
    os.makedirs(os.path.join(out, "src"), exist_ok=True)
    with open(os.path.join(out, "Cargo.toml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f'[package]\nname = "{name}"\nversion = "0.0.1"\nedition = "2021"\npublish = false\n\n[dependencies]\n'
                 f'reaxt = {{ path = "{reaxt_path}" }}\nreaxt-actions = {{ path = "{reaxt_path}/reaxt-actions" }}\n')
    p = os.path.join(out, "src", "main.rs")
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render(routes, name, pages, src_root))
    return p
