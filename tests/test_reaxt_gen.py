from torporea.reaxt_gen import render


def test_render_stubs():
    s = render([("express", "GET", "/users/:id", "s.js"), ("nest", "POST", "/cats", "c.ts"), ("express", "GET", "/users/:id", "t.js")])
    assert '"GetUsersById"' in s and '"GetUsersById2"' in s and '"Cats"' in s
    assert "Denied::new(501" in s and "TODO: port GET /users/:id from s.js" in s


def test_pages():
    from torporea.reaxt_gen import page_file
    assert page_file("/") == "index.rs" and page_file("/blog/:slug") == "blog/[slug].rs" and page_file("/d/*rest") == "d/[...rest].rs"
    s = render([], pages=[("/blog/:slug", "pages/blog/[slug].tsx")])
    assert '.page("blog/[slug].rs"' in s and "TODO: port page /blog/:slug" in s


def test_component_with_state_and_router(tmp_path):
    from torporea.inventory import inventory
    (tmp_path / "App.jsx").write_text('<Routes><Route path="/c" element={<Counter />} /></Routes>', encoding="utf-8")
    (tmp_path / "Counter.jsx").write_text(
        'export function Counter(){ const [n, setN] = useState(0); useEffect(()=>{fetch("/api/x")},[]);\n'
        'return (<div><p>count={n}</p><button onClick={() => setN(n + 1)}>+1</button></div>); }', encoding="utf-8")
    inv = inventory(str(tmp_path))
    assert ("/c", "App.jsx#Counter") in inv["pages"]
    s = render([], pages=[("/c", "App.jsx#Counter")], src_root=str(tmp_path))
    assert "use_state(|| 0i32)" in s and "on_click" in s and "s.update(|c| c + 1i32)" in s
    assert "not ported: useEffect; data fetching fetch(" in s


def test_child_component_inlined(tmp_path):
    (tmp_path / "Nav.jsx").write_text('export function Nav(){ return (<nav><a href="/">{title}</a></nav>); }', encoding="utf-8")
    (tmp_path / "Page.jsx").write_text('export function Page(){ return (<main><Nav title="x" /><p>hi</p></main>); }', encoding="utf-8")
    s = render([], pages=[("/p", "Page.jsx")], src_root=str(tmp_path))
    assert 'element("nav")' in s and 'data-component", "Nav"' in s and "props title not passed" not in s and 'VNode::text("x")' in s


def test_fetch_detection_maps_to_action(tmp_path):
    from torporea.jsx import fetch_calls
    t = 'useEffect(()=>{ fetch("/api/users/7"); axios.post("/api/cats", d); fetch("/x", {method: "DELETE"}) }, [])'
    assert fetch_calls(t) == [("GET", "/api/users/7"), ("POST", "/api/cats"), ("DELETE", "/x")]
    (tmp_path / "P.jsx").write_text(
        'export function P(){ useEffect(()=>{ fetch("/api/users/7"); axios.post("/api/cats", d); axios.get("/nope") },[]);\n'
        'return (<div><p>hi</p></div>); }', encoding="utf-8")
    s = render([("express", "GET", "/users/:id", "s.js"), ("express", "POST", "/cats", "c.js")],
               pages=[("/p", "P.jsx")], src_root=str(tmp_path))
    assert "GET /api/users/7 -> Reaxt action app.Routes/GetUsersById" in s
    assert "// page /p: POST /api/cats maps to action app.Routes/Cats" in s
    assert "GET /nope: no matching route in inventory" in s
    assert "data-todo" in s


def test_express_literal_handlers(tmp_path):
    from torporea.express_body import handler_results
    (tmp_path / "s.js").write_text(
        "app.get('/ping', (req, res) => res.send('pong'));\n"
        "app.get('/info', (req, res) => { return res.json({ name: 'x', n: [1, 2], ok: true }); });\n"
        "app.post('/calc', (req, res) => { const a = 1; res.json({a}); });\n"
        "app.get('/dyn', (req, res) => res.json({t: Date.now()}));\n"
        "app.get('/u/:id', (req, res) => res.status(404).json({ id: req.params.id, q: req.query.l }));\n", encoding="utf-8")
    r = handler_results(str(tmp_path))
    assert r[("GET", "/ping")].value == "pong"
    assert r[("GET", "/info")].value == {"name": "x", "n": [1, 2], "ok": True}
    assert r[("GET", "/u/:id")].status == 404 and r[("GET", "/u/:id")].value["q"] == "@@query:l"
    assert ("POST", "/calc") not in r and ("GET", "/dyn") not in r
    s = render([("express", "GET", "/ping", "s.js"), ("express", "POST", "/calc", "s.js"), ("express", "GET", "/info", "s.js"),
                ("express", "GET", "/u/:id", "s.js")], src_root=str(tmp_path))
    assert 'Ok("pong".to_string())' in s and "TODO: port POST /calc" in s
    assert "wire_struct!(GetInfoOut { name: String, n: Vec<i64>, ok: bool })" in s
    assert "struct GetUByIdIn { id: String, l: Option<String> }" in s and "Denied::new(404" in s


def test_express_201_uses_action_status(tmp_path):
    (tmp_path / "s.js").write_text(
        "app.post('/mk', (req, res) => res.status(201).json({ ok: true }));\n"
        "app.get('/mv', (req, res) => res.status(302).send('x'));\n", encoding="utf-8")
    s = render([("express", "POST", "/mk", "s.js"), ("express", "GET", "/mv", "s.js")], src_root=str(tmp_path))
    assert ".action_status(&" in s and "Ok((201, " in s
    assert "status 302 cannot be set" in s and s.count(".action_status(&") == 1


def test_express_redirect_and_headers(tmp_path):
    from torporea.express_body import handler_results
    (tmp_path / "s.js").write_text(
        "app.get('/old', (req, res) => res.redirect('/new'));\n"
        "app.get('/moved', (req, res) => res.redirect(301, '/to'));\n"
        "app.get('/h', (req, res) => { res.set('X-Trace', 't1'); res.status(201).json({ ok: true }); });\n"
        "app.get('/c', (req, res) => res.set({ 'X-A': 'a' }).status(302).redirect('/z'));\n"
        "app.get('/bad', (req, res) => res.set('Content-Length', '1').json({ a: 1 }));\n"
        "app.get('/badloc', (req, res) => res.redirect(`/u/${req.params.id}`));\n"
        "app.get('/odd', (req, res) => res.redirect(200, '/x'));\n", encoding="utf-8")
    r = handler_results(str(tmp_path))
    assert r[("GET", "/old")].redirect == "/new" and r[("GET", "/old")].status == 302
    assert r[("GET", "/moved")].status == 301
    assert r[("GET", "/h")].headers == [("X-Trace", "t1")] and r[("GET", "/h")].status == 201
    assert r[("GET", "/c")].redirect == "/z" and r[("GET", "/c")].headers == [("X-A", "a")]
    assert all(k not in r for k in [("GET", "/bad"), ("GET", "/odd")])
    assert r[("GET", "/badloc")].redirect_parts == [("lit", "/u/"), ("param", "id")] and r[("GET", "/badloc")].status == 302
    s = render([("express", "GET", "/old", "s.js"), ("express", "GET", "/h", "s.js"), ("express", "GET", "/c", "s.js"),
                ("express", "GET", "/bad", "s.js")], src_root=str(tmp_path))
    assert 'ActionReply::redirect(302, "/new")' in s
    assert '.action_reply(&' in s and 'ActionReply::status(201, ' in s and '.header("X-Trace", "t1")' in s
    assert s.count(".action_reply(&") == 3 and "TODO: port GET /bad" in s


def test_component_lookup_returns_only_that_component(tmp_path):
    from torporea.reaxt_gen import _component_text

    (tmp_path / "App.jsx").write_text(
        "function Home() { return <h1>Home</h1>; }\nexport default function App() { return <Routes />; }\n"
    )
    text = _component_text(str(tmp_path), "App.jsx#Home")
    assert "Home" in text and "Routes" not in text


def test_served_html_does_not_name_source_files(tmp_path):
    from torporea.reaxt_gen import render

    src = render([], "x", [("/", "src/Secret.jsx")], str(tmp_path))
    code = [line for line in src.splitlines() if not line.lstrip().startswith("//")]
    assert "Secret.jsx" in src and "Secret.jsx" not in "".join(code)


def test_php_output_keeps_only_used_helpers():
    from torporea.php import _prune_helpers

    helpers = "/// a\nfn used() {\n    inner()\n}\n\nfn inner() {\n}\n\nfn unused() {\n}\n\nconst DEAD: u8 = 0;\n"
    out = _prune_helpers(helpers, "used()")
    assert "fn used" in out and "fn inner" in out
    assert "unused" not in out and "DEAD" not in out
