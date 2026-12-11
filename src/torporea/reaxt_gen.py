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
    words = re.findall(r"[A-Za-z0-9]+", path.replace(":", " By ").replace("*", " By "))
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
                m = pat.search(tx)
                if m:
                    return _slice_component(tx, m)
    return None


def _slice_component(text: str, m) -> str:
    """Only the matched component: stop at the next top-level definition."""
    nxt = re.compile(r"^(?:export\b|function\b|class\b|(?:const|let|var)\s+[A-Z])", re.M).search(text, m.end())
    return text[m.start():nxt.start() if nxt else len(text)]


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


_SIGNED_HELPERS = """
    // signed cookies (cookie-parser format `s:<value>.<HMAC-SHA256 base64 without padding>`); the secret comes from the environment
    fn cookie_secret() -> Option<String> { std::env::var("COOKIE_SECRET").ok().filter(|s| !s.is_empty()) }
    fn cookie_mac(secret: &str, v: &str) -> hmac::Hmac<sha2::Sha256> {
        use hmac::Mac;
        let mut m = <hmac::Hmac<sha2::Sha256> as Mac>::new_from_slice(secret.as_bytes()).expect("hmac key");
        m.update(v.as_bytes());
        m
    }
    fn sign_cookie_header(name: &str, raw: &str, attrs: &str) -> Result<String, reaxt::backend::Denied> {
        use base64::Engine;
        use hmac::Mac;
        let secret = cookie_secret().ok_or_else(|| reaxt::backend::Denied::new(500, "COOKIE_SECRET is not set"))?;
        let sig = base64::engine::general_purpose::STANDARD_NO_PAD.encode(cookie_mac(&secret, raw).finalize().into_bytes());
        Ok(format!("{}={}{}", name, reaxt::backend::encode_uri_component(&format!("s:{}.{}", raw, sig)), attrs))
    }
    fn pct_decode(s: &str) -> Option<String> {
        let b = s.as_bytes();
        let mut out = Vec::with_capacity(b.len());
        let mut i = 0;
        while i < b.len() {
            if b[i] == b'%' {
                let h = std::str::from_utf8(b.get(i + 1..i + 3)?).ok()?;
                out.push(u8::from_str_radix(h, 16).ok()?);
                i += 3;
            } else {
                out.push(b[i]);
                i += 1;
            }
        }
        String::from_utf8(out).ok()
    }
    // req.signedCookies.<name>: the verified value, or "" when absent, unsigned or tampered with (Express gives false/undefined)
    fn signed_cookie_value(c: &reaxt::backend::Ctx, name: &str) -> String {
        use base64::Engine;
        use hmac::Mac;
        let (Some(secret), Some(h)) = (cookie_secret(), c.header("cookie")) else { return String::new() };
        for part in h.split(';') {
            let Some((k, v)) = part.trim().split_once('=') else { continue };
            if k != name { continue }
            let Some(d) = pct_decode(v) else { return String::new() };
            let Some((val, sig)) = d.strip_prefix("s:").and_then(|x| x.rsplit_once('.')) else { return String::new() };
            let Ok(sb) = base64::engine::general_purpose::STANDARD_NO_PAD.decode(sig) else { return String::new() };
            return if cookie_mac(&secret, val).verify_slice(&sb).is_ok() { val.to_string() } else { String::new() };
        }
        String::new()
    }
"""

_SIGNED_DEPS = 'hmac = "0.12"\nsha2 = "0.10"\nbase64 = "0.22"\n'


def _uses_signed(text: str) -> bool:
    return "sign_cookie_header(" in text or "signed_cookie_value(" in text


def render(routes: list, name: str = "ported-app", pages: list = (), src_root: str = "", extra_literal: dict = None) -> str:
    seen, consts, regs, names, defs = set(), [], [], [], []
    literal = {}
    if src_root:
        from .express_body import handler_results
        literal = handler_results(src_root)
    literal.update(extra_literal or {})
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
        if fw in ("flask", "bottle", "perl") and callable(literal.get((m, path))):
            em = literal[(m, path)](mn, c, path)  # reaxt_bridge.Emit: typed action from the Flask/Bottle/Perl tree
        elif fw in ("express", "nest") and (m, path) in literal:
            from .express_gen import emit
            em = emit(mn, c, path, literal[(m, path)])
        if em:
            edefs, (tin, tout), closure, enotes = em
            defs.extend(d for d in edefs if d not in defs)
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
        consts.append(f'    const {c}: reaxt_actions::Action<{tin}, {tout}> = reaxt_actions::Action::new("app.Routes", "{mn}");')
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
                        notes.append(f"{fm} {fu} -> Reaxt action app.Routes/{act} (call it instead of fetch)")
                        fetched.append(f"        // page {route}: {fm} {fu} maps to action app.Routes/{act}")
                    else:
                        notes.append(f"{fm} {fu}: no matching route in inventory (add an action)")
                        fetched.append(f"        // page {route}: {fm} {fu} has no matching route in the inventory")
                if notes:
                    msg += " | not ported: " + "; ".join(notes).replace('"', "'")
        pg.extend(fetched)
        # file names and notes stay in the Rust source; the served HTML only names the route
        pg.append("        // " + " ".join(msg.split()))
        msg = f"TODO: port page {route}".replace('"', "'")
        if body:
            pg.append(f'        .page("{page_file(route)}", reaxt::RenderMode::SsrHydrate, |_| reaxt::react::VNode::element("main").attr("data-todo", "{msg}").child({body}).build())')
            continue
        pg.append(f'        .page("{page_file(route)}", reaxt::RenderMode::SsrHydrate, |_| reaxt::react::VNode::element("main").child(reaxt::react::VNode::text("{msg}")).build())')
    return ('//! Generated by 2rporea. Only literal responses are ported; other handlers answer 501.\n'
            'fn main() {\n    use reaxt::app::App;\n    use reaxt_actions::ModuleActions;\n    use std::sync::Arc;\n\n'
            + (_SIGNED_HELPERS if _uses_signed("\n".join(defs + regs)) else "") + ("\n".join(defs) + "\n" if defs else "") + "\n".join(consts) + '\n    let port = std::env::args().nth(1).unwrap_or_else(|| "8080".into());\n'
            f'    let app = App::new("{name}")\n        .global_guard(reaxt_actions::csrf_guard)\n'
            '        .module(\n            reaxt::backend::Module::new()\n' + "\n".join(regs) + '\n        )\n' + ("\n".join(pg) + "\n" if pg else "") + '        .finish();\n'
            '    let l = std::net::TcpListener::bind(format!("127.0.0.1:{port}")).expect("bind");\n'
            '    reaxt::server::serve(Arc::new(app), l);\n}\n')


def write(out: str, routes: list, reaxt_path: str = "../Reaxt", name: str = "ported-app", pages: list = (), src_root: str = "", extra_literal: dict = None) -> str:
    os.makedirs(os.path.join(out, "src"), exist_ok=True)
    src = render(routes, name, pages, src_root, extra_literal)
    with open(os.path.join(out, "Cargo.toml"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(f'[package]\nname = "{name}"\nversion = "0.0.1"\nedition = "2021"\npublish = false\n\n[dependencies]\n'
                 f'reaxt = {{ path = "{reaxt_path}" }}\nreaxt-actions = {{ path = "{reaxt_path}/reaxt-actions" }}\n')
        if _uses_signed(src):
            fh.write(_SIGNED_DEPS)
    p = os.path.join(out, "src", "main.rs")
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(src)
    return p
