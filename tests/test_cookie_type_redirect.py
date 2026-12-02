from torporea.express_body import handler_results
from torporea.reaxt_gen import render

JS = (
    "app.get('/ck', (req, res) => res.cookie('sid', 'a b', { httpOnly: true, secure: true, sameSite: 'lax', maxAge: 3600000, path: '/app' }).json({ ok: true }));\n"
    "app.get('/ck2', (req, res) => { res.cookie('a', '1'); res.cookie('b', '2'); res.send('hi'); });\n"
    "app.get('/ty', (req, res) => res.type('html').send('<b>x</b>'));\n"
    "app.get('/ty2', (req, res) => res.type('application/x-evil').send('x'));\n"
    "app.get('/inj', (req, res) => res.cookie('a', '1', { path: '/x; Domain=evil.com' }).json({}));\n"
    "app.get('/inj2', (req, res) => res.cookie('a\\r\\nSet-Cookie: b', '1').json({}));\n"
    "app.get('/inj3', (req, res) => res.cookie('a', '1', { sameSite: 'weird' }).json({}));\n"
    "app.get('/u/:id', (req, res) => res.redirect('/profile/' + req.params.id + '/home'));\n"
    "app.get('/w/:id', (req, res) => res.redirect(`/w2/${req.params.id}`));\n"
    "app.get('/open/:id', (req, res) => res.redirect(`//evil.com/${req.params.id}`));\n"
    "app.get('/open2/:id', (req, res) => res.redirect(req.params.id));\n"
)


def test_express_cookie_type_dynamic_redirect(tmp_path):
    (tmp_path / "s.js").write_text(JS, encoding="utf-8")
    r = handler_results(str(tmp_path))
    assert r[("GET", "/ck")].headers == [("Set-Cookie", "sid=a%20b; Path=/app; Max-Age=3600; HttpOnly; Secure; SameSite=Lax")]
    assert [h[1] for h in r[("GET", "/ck2")].headers] == ["a=1; Path=/", "b=2; Path=/"]
    assert r[("GET", "/ty")].content_type == "html" and ("GET", "/ty2") not in r
    assert all(("GET", k) not in r for k in ("/inj", "/inj2", "/inj3", "/open/:id", "/open2/:id"))
    assert r[("GET", "/u/:id")].redirect_parts == [("lit", "/profile/"), ("param", "id"), ("lit", "/home")]
    assert r[("GET", "/w/:id")].redirect_parts == [("lit", "/w2/"), ("param", "id")]
    s = render([("express", "GET", "/ck", "s.js"), ("express", "GET", "/ty", "s.js"), ("express", "GET", "/u/:id", "s.js"),
                ("express", "GET", "/inj", "s.js")], src_root=str(tmp_path))
    assert '.header("Set-Cookie", "sid=a%20b; Path=/app' in s and '.content_type("html")' in s
    assert 'format!("/profile/{}/home", reaxt::backend::encode_uri_component(&i.id))' in s and "TODO: port GET /inj" in s
