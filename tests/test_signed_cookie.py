from torporea.express_body import handler_results
from torporea.reaxt_gen import render, write

JS = (
    "app.get('/login', (req, res) => res.cookie('sid', 'u 1', { signed: true, httpOnly: true, path: '/app' }).json({ ok: true }));\n"
    "app.get('/me', (req, res) => res.json({ sid: req.signedCookies.sid }));\n"
    "app.get('/me2', (req, res) => res.send(req.signedCookies.sid));\n"
    "app.get('/plain', (req, res) => res.cookie('a', '1', { signed: false }).json({}));\n"
    "app.get('/bad', (req, res) => res.cookie('a', '1', { signed: 'yes' }).json({}));\n"
)
ROUTES = [("express", "GET", p, "s.js") for p in ("/login", "/me", "/me2", "/plain", "/bad")]


def test_signed_cookie_converts(tmp_path):
    (tmp_path / "s.js").write_text(JS, encoding="utf-8")
    r = handler_results(str(tmp_path))
    assert r[("GET", "/login")].headers[0][1].name == "sid"
    assert r[("GET", "/login")].headers[0][1].attrs == "; Path=/app; HttpOnly"
    assert r[("GET", "/plain")].headers == [("Set-Cookie", "a=1; Path=/")] and ("GET", "/bad") not in r
    s = render(ROUTES, src_root=str(tmp_path))
    assert '.header("Set-Cookie", sign_cookie_header("sid", "u 1", "; Path=/app; HttpOnly")?)' in s
    assert 'signed_cookie_value(c, "sid")' in s and 'std::env::var("COOKIE_SECRET")' in s
    assert "TODO: port GET /bad" in s


def test_no_helpers_without_signed(tmp_path):
    (tmp_path / "s.js").write_text("app.get('/a', (req, res) => res.cookie('a', '1').json({}));\n", encoding="utf-8")
    s = render([("express", "GET", "/a", "s.js")], src_root=str(tmp_path))
    assert "sign_cookie_header" not in s
    out = tmp_path / "o"
    write(str(out), [("express", "GET", "/a", "s.js")], src_root=str(tmp_path))
    assert "hmac" not in (out / "Cargo.toml").read_text()


def test_deps_written_when_signed(tmp_path):
    (tmp_path / "s.js").write_text(JS, encoding="utf-8")
    out = tmp_path / "o"
    write(str(out), ROUTES, src_root=str(tmp_path))
    t = (out / "Cargo.toml").read_text()
    assert 'hmac = "0.12"' in t and 'sha2 = "0.10"' in t and 'base64 = "0.22"' in t
