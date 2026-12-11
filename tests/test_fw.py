"""Flask / Bottle (pyweb.py) and extended Mojolicious / Dancer (perl.py) on the shipped samples."""
import os

from torporea import perl, pyweb
from torporea.convert import run
from torporea.detect import scan

EX = os.path.join(os.path.dirname(__file__), "..", "examples", "fw")


def _by(rts):
    return {(r[0], r[1]): r[3] for r in rts}


def test_detect_bottle_and_flask():
    assert {f.framework for f in scan(os.path.join(EX, "bottle"))} == {"bottle"}
    assert {f.framework for f in scan(os.path.join(EX, "flask"))} == {"flask"}


def test_flask_routes():
    rs = _by(pyweb.routes(os.path.join(EX, "flask")))
    assert rs[("GET", "/")] == ("raw", rs[("GET", "/")][1], False)
    assert '"Welcome"' in rs[("GET", "/")][1]
    item = rs[("GET", "/items/:item_id")][1]
    assert "let p_item_id: i64" in item and "from_u16(404)" in item and "wrapping_add" in item and 'q.get("q")' in item
    search = rs[("GET", "/search")][1]
    assert "parse::<i64>().ok()).unwrap_or(1i64)" in search and '"page "' in search
    create = rs[("POST", "/items")][1]
    assert "from_u16(201)" in create and '"x-kind"' in create
    st = rs[("GET", "/status")][1]
    assert '"x-app"' in st and '"flask-sample"' in st  # @app.after_request header on every response
    assert "from_u16(410)" in rs[("GET", "/gone")][1] and '"x-app"' in rs[("GET", "/gone")][1]
    assert rs[("GET", "/db")] is None


def test_bottle_routes():
    rs = _by(pyweb.routes(os.path.join(EX, "bottle")))
    assert "let p_item_id: i64" in rs[("GET", "/items/:item_id")][1]
    assert 'q.get("q")' in rs[("GET", "/search")][1]
    assert '"Gone away"' in rs[("GET", "/gone")][1]
    assert rs[("GET", "/db")] is None


def test_pyweb_rejects(tmp_path):
    (tmp_path / "a.py").write_text(
        "from flask import Flask, request\napp = Flask(__name__)\n"
        "@app.get('/f/<float:x>')\ndef f(x):\n    return 'x'\n"
        "@app.get('/n')\ndef n():\n    return 5\n"
        "@app.get('/h')\ndef h():\n    return 'x', 200, {'Content-Length': '1'}\n"
        "@app.get('/b')\ndef b():\n    return request.args['k']\n"
        "@app.get('/i')\ndef i():\n    for x in []:\n        pass\n    return 'b'\n"
        "@app.get('/j')\ndef j():\n    if request.args.get('a'):\n        return 'a'\n", encoding="utf-8")
    rs = _by(pyweb.routes(str(tmp_path)))
    assert all(v is None for v in rs.values()) and len(rs) == 6


def test_perl_samples():
    for d in ("mojolicious", "dancer"):
        rs = _by(perl.routes(os.path.join(EX, d)))
        assert rs[("GET", "/")] == ("text", [("lit", "Welcome")])
        assert "form_decode" in rs[("GET", "/hello/:name")][1]
        items = rs[("GET", "/items/:id")][1]
        assert 'input.get("q")' in items and "serde_json::Value::Null" in items
        it = rs[("POST", "/items")]
        if d == "dancer":  # serializer JSON: a body that is not JSON gives 500
            assert it[0] == "raw" and "from_u16(500)" in it[1] and "created" in it[1]
        else:
            assert it == ("status", 201, ("text", [("lit", "created")]))
        assert rs[("GET", "/gone")] == ("status", 410, ("text", [("lit", "Gone")]))
        assert rs[("GET", "/status")] == ("json", {"ok": 1, "tags": ["a", "b"], "nil": None})
        assert rs[("GET", "/db")] is None


def test_convert_lists_501_in_migration(tmp_path):
    for d in ("flask", "dancer"):
        out = tmp_path / d
        assert run(os.path.join(EX, d), str(out), rpoem_path="F:/RPoem") == 0
        mig = (out / "MIGRATION.md").read_text(encoding="utf-8")
        assert "Routes answering 501" in mig and "`GET /db`" in mig
        sub = "backend-pyweb" if d == "flask" else "backend-perl"
        assert (out / sub / "src" / "main.rs").exists()


def test_branches_and_bodies():
    rs = _by(pyweb.routes(os.path.join(EX, "flask")))
    greet = rs[("GET", "/greet")][1]
    assert greet.count("if ") >= 2 and "from_u16(400)" in greet and "from_u16(403)" in greet
    echo = rs[("POST", "/api/echo")][1]
    assert 'bjson.get("n")' in echo and "from_u16(415)" in echo and "from_u16(422)" in echo
    assert 'bform.get("title")' in rs[("POST", "/form")][1]
    # Bottle request.json has no 415 check (Bottle gives None for non-JSON bodies)
    assert "UNSUPPORTED_MEDIA_TYPE" not in _by(pyweb.routes(os.path.join(EX, "bottle")))[("POST", "/api/echo")][1]
    # Flask JSON keys are sorted, Bottle keeps source order
    assert rs[("POST", "/form")][1].index('"kind"') < rs[("POST", "/form")][1].index('"title"')
    b = _by(pyweb.routes(os.path.join(EX, "bottle")))[("POST", "/form")][1]
    assert b.index('"title"') < b.index('"kind"')


def test_perl_bodies():
    m = _by(perl.routes(os.path.join(EX, "mojolicious")))
    assert 'mj.as_ref().and_then(|m| m.get("n"))' in m[("POST", "/api/echo")][1]  # body as JSON, any Content-Type
    d = _by(perl.routes(os.path.join(EX, "dancer")))
    form = d[("POST", "/form")][1]  # serializer JSON: body_parameters is the JSON body
    assert 'm.get("title")' in form and "from_u16(500)" in form
    assert 'm.get("who")' in d[("POST", "/data")][1]


def test_reaxt_actions(tmp_path):
    from torporea.reaxt_bridge import collect, emit_tree
    routes, lit = collect(os.path.join(EX, "flask"))
    assert ("flask", "GET", "/db", "app.py") in routes and ("GET", "/db") not in lit
    greet = lit[("GET", "/greet")]("GetGreet", "GET_GREET", "/greet")
    assert greet[1] == ("GetGreetIn", "String") and "Denied::new(400, \"name required\")" in greet[2] and "Denied::new(403" in greet[2]
    item = lit[("GET", "/items/:item_id")]("GetItem", "C", "/items/:item_id")
    assert "Option<String>" in item[0][1] and "Denied::new(404" in item[2] and "item_id: String" in item[0][0]
    # the blueprint's before_request reads a header: read from the Connect call's headers (Ctx::header)
    dl = lit[("DELETE", "/api/notes/:note_id")]("Del", "C", "/api/notes/:note_id")
    assert dl is not None and 'c.header("x-token")' in dl[2]
    # form fields become Option<String> inputs; JSON bodies (any type) stay 501
    form = lit[("POST", "/form")]("Form", "C", "/form")
    assert "title: Option<String>" in form[0][0] and "ActionReply::status(201," in form[2] and ".header(\"X-App\"" in form[2]
    assert "LightValue" in lit[("POST", "/api/echo")]("Echo", "C", "/api/echo")[0][0]
    out = tmp_path / "o"
    assert run(os.path.join(EX, "mojolicious"), str(out), rpoem_path="F:/RPoem") == 0
    main = (out / "reaxt-server" / "src" / "main.rs").read_text(encoding="utf-8")
    assert '"GetStatus"' in main and "Denied::new(410" in main and "TODO: port GET /db" in main
    assert "GetItemsByIdIn" in main and "Option<String>" in main


def test_blueprint_and_methodview():
    rs = _by(pyweb.routes(os.path.join(EX, "flask")))
    ping = rs[("GET", "/api/ping")][1]
    assert ping.index("let h_x_token") < ping.index('"pong"') and "from_u16(401)" in ping
    assert "from_u16(204)" in rs[("DELETE", "/api/notes/:note_id")][1]
    assert ("GET", "/old/ping") not in rs  # register_blueprint(url_prefix=) wins


def test_bottle_json_500_and_mojo_json_only():
    b = _by(pyweb.routes(os.path.join(EX, "bottle")))[("POST", "/api/echo")][1]
    assert "from_u16(500)" in b and "from_u16(415)" not in b
    m = _by(perl.routes(os.path.join(EX, "mojolicious")))[("POST", "/api/echo")][1]
    assert "let jct = " in m and "if jct" in m


def test_perl_prefixes():
    m = _by(perl.routes(os.path.join(EX, "mojolicious")))
    assert m[("GET", "/admin")] == ("text", [("lit", "admin home")])
    assert m[("GET", "/admin/users/:id")] is not None
    assert m[("GET", "/secret/data")] is None  # behind an under callback (gate)
    d = _by(perl.routes(os.path.join(EX, "dancer")))
    assert d[("GET", "/v/info")] == ("json", {"scope": "v"})
    assert d[("GET", "/w/ping")] == ("text", [("lit", "w-pong")])
    assert d[("GET", "/after")] == ("text", [("lit", "after")])


def test_bottle_mount_and_app_hook(tmp_path):
    assert ("GET", "/sub/hi") in _by(pyweb.routes(os.path.join(EX, "bottle")))
    (tmp_path / "a.py").write_text(
        "from flask import Flask, abort, request\napp = Flask(__name__)\n"
        "@app.before_request\ndef gate():\n    if not request.headers.get('X-Key'):\n        abort(401)\n"
        "@app.get('/x')\ndef x():\n    return 'x'\n"
        "@app.before_request\ndef bad():\n    log(request)\n", encoding="utf-8")
    rs = pyweb.routes(str(tmp_path))
    assert rs[0][3] is None and "before_request hook" in rs[0][6]


def test_after_request_and_bottle_hooks():
    rs = _by(pyweb.routes(os.path.join(EX, "flask")))
    data = rs[("POST", "/api/data")][1]
    # the blueprint token check comes before the 415 check of get_json()
    assert data.index("from_u16(401)") < data.index("from_u16(415)")
    b = _by(pyweb.routes(os.path.join(EX, "bottle")))
    hi = b[("GET", "/sub/hi")][1]
    assert "from_u16(403)" in hi and '"bottle-sample"' not in hi  # mounted app keeps its own hooks
    assert '"bottle-sample"' in b[("GET", "/")][1]


def test_after_request_on_error_responses():
    rs = _by(pyweb.routes(os.path.join(EX, "flask")))
    item = rs[("GET", "/items/:item_id")][1]
    assert item.count('"x-app"') >= 3  # the int-converter 404s and the success response


def test_mojo_under_gate_body():
    from torporea import perl
    rs = {(r[0], r[1]): r for r in perl.routes(os.path.join(EX, "mojolicious"))}
    vip = rs[("GET", "/vip/hello")][3][1]
    assert "h_x_token" in vip and "from_u16(401)" in vip
    assert rs[("GET", "/key/x")][3] is not None and "404" in rs[("GET", "/key/x")][3][1]
    assert rs[("GET", "/secret/data")][3] is None  # session() in the gate is not translated


def test_reaxt_json_body_typed_by_use():
    from torporea import reaxt_bridge
    _, lit = reaxt_bridge.collect(os.path.join(EX, "flask"))
    sc = lit[("POST", "/score")]("Score", "C", "/score")
    assert "level: Option<i64>" in sc[0][0] and "user: Option<String>" in sc[0][0]
    assert "Some(3i64)" in sc[2]
    assert "LightValue" in lit[("POST", "/api/echo")]("Echo", "C", "/api/echo")[0][0]  # n only echoed: passed through


def test_reaxt_mojo_json_text():
    from torporea import reaxt_bridge
    _, lit = reaxt_bridge.collect(os.path.join(EX, "mojolicious"))
    hi = lit[("POST", "/hi")]("Hi", "C", "/hi")
    assert "who: Option<String>" in hi[0][0]
    assert "LightValue" in lit[("POST", "/api/echo")]("Echo", "C", "/api/echo")[0][0]  # only echoed: passed through


def test_bottle_merge_uses_parent_hooks():
    b = _by(pyweb.routes(os.path.join(EX, "bottle")))
    assert '"bottle-sample"' in b[("GET", "/extra")][1]


def test_flask_errorhandler():
    rs = _by(pyweb.routes(os.path.join(EX, "flask")))
    g = rs[("GET", "/greet")][1]
    assert "no entry" in g and "from_u16(403)" in g


def test_flask_404_handler_as_fallback(tmp_path):
    from torporea import pyweb as pw
    pw.write(os.path.join(EX, "flask"), str(tmp_path), rpoem_path="F:/RPoem")
    main = (tmp_path / "src" / "main.rs").read_text(encoding="utf-8")
    assert ".not_found(h" in main and "no such page" in main and "__rporea_not_found__" not in main


def test_flask_exception_class_handlers():
    rs = _by(pyweb.routes(os.path.join(EX, "flask")))
    b = rs[("GET", "/buy/:n")][1]
    assert "from_u16(409)" in b and 'shop' in b and "Internal Server Error" in b


def test_flask_teardown_listed(tmp_path):
    out = tmp_path / "o"
    assert run(os.path.join(EX, "flask"), str(out), rpoem_path="F:/RPoem") == 0
    mig = (out / "MIGRATION.md").read_text(encoding="utf-8")
    assert "## Not ported" in mig and "close_db" in mig


def test_flask_errorhandler_uses_e(tmp_path):
    rs = _by(pyweb.routes(os.path.join(EX, "flask")))
    assert 'short and stout' in rs[("GET", "/tea")][1] and "from_u16(418)" in rs[("GET", "/tea")][1]
    assert 'Gone' in rs[("GET", "/gone")][1] and "from_u16(410)" in rs[("GET", "/gone")][1]
    app = tmp_path / "a"
    app.mkdir()
    (app / "app.py").write_text(
        "from flask import Flask, abort\napp = Flask(__name__)\n\n"
        "@app.errorhandler(404)\ndef nf(e):\n    return {'d': e.description, 's': str(e)}, 404\n\n"
        "@app.get('/a')\ndef a():\n    abort(404, 'no a')\n\n"
        "@app.get('/b')\ndef b():\n    abort(404)\n", encoding="utf-8")
    r = _by(pyweb.routes(str(app)))
    assert 'no a' in r[("GET", "/a")][1] and '404 Not Found: no a' in r[("GET", "/a")][1]
    assert r[("GET", "/b")] is None  # Werkzeug's default description is not copied: 501


def test_bottle_plugin_apply_and_skip():
    from torporea import pyweb
    r = {x[1]: x for x in pyweb.routes(os.path.join(EX, "bottle"))}
    g = str(r["/guarded"][3])
    assert "401" in g and "x-plugin" in g and g.index("x-plugin") > g.index("401")  # not on the abort
    assert "x-plugin" not in str(r["/skipped"][3])


def test_bottle_unknown_plugin_is_501(tmp_path):
    from torporea import pyweb
    (tmp_path / "app.py").write_text("from bottle import Bottle\nfrom bottle_sqlite import SQLitePlugin\napp = Bottle()\n"
                                     "app.install(SQLitePlugin(dbfile='x'))\n@app.get('/a')\ndef a():\n    return 'a'\n"
                                     "@app.get('/b', skip=True)\ndef b():\n    return 'b'\n")
    r = {x[1]: x for x in pyweb.routes(str(tmp_path))}
    assert r["/a"][3] is None and "plugin" in r["/a"][6]
    assert r["/b"][3] is not None


def test_mojo_two_gates_and_dancer_any_get():
    from torporea import perl
    r = {(x[0], x[1]): x for x in perl.routes(os.path.join(EX, "mojolicious"))}
    t = str(r[("GET", "/two/in/z")][3])
    assert "outer" in t and "two gates" in t
    d = {(x[0], x[1]): x for x in perl.routes(os.path.join(EX, "dancer"))}
    assert "is_err()" not in str(d[("GET", "/anyd")][3]) and "is_err()" in str(d[("POST", "/anyd")][3])


def test_bottle_class_plugin_and_skip_by_name():
    r = {x[1]: x for x in pyweb.routes(os.path.join(EX, "bottle"))}
    assert "x-stamp" in str(r["/stamped"][3]) and "x-stamp" not in str(r["/unstamped"][3])


def test_mojo_gate_stash():
    r = {x[1]: x for x in perl.routes(os.path.join(EX, "mojolicious"))}
    t = str(r["/me/info"][3])
    assert "member" in t and "login first" in t and 'input.get(\\"u\\")' in t.replace('"', '\\"') or 'input.get("u")' in t


def test_gate_stash_on_placeholder_is_501(tmp_path):
    (tmp_path / "a.pl").write_text("use Mojolicious::Lite;\ngroup {\n  under '/g' => sub ($c) { $c->stash(id => 'x'); return 1; };\n"
                                   "  get '/:id' => sub ($c) { $c->render(text => $c->stash('id')) };\n};\napp->start;\n")
    assert perl.routes(str(tmp_path))[0][3] is None


def test_flask_nested_blueprint_add_url_rule_make_response():
    r = {x[1]: x for x in pyweb.routes(os.path.join(EX, "flask"))}
    d = str(r["/admin/reports/daily"][3])
    assert "x-role" in d and "x-report" in d  # parent blueprint's hook, make_response headers
    assert r["/admin/health"][3] is not None


def test_mojo_unset_stash_and_blank_compare():
    r = {x[1]: x for x in perl.routes(os.path.join(EX, "mojolicious"))}
    assert 'unwrap_or("")' in str(r["/blank/x"][3]).replace('\\"', '"')
    assert "nick" not in str(r["/me/who"][3])


def test_flask_redirect_url_for_and_response():
    r = {x[1]: x for x in pyweb.routes(os.path.join(EX, "flask"))}
    assert '"/status"' in str(r["/home"][3]) and "301" in str(r["/legacy"][3])
    assert "/admin/reports/daily" in str(r["/to-report"][3])
    assert "text/csv" in str(r["/csv"][3]) and "text/plain" in str(r["/plain"][3])


def test_bottle_params_and_callback_routes():
    r = {(x[0], x[1]): x for x in pyweb.routes(os.path.join(EX, "bottle"))}
    assert "or_else" in str(r[("GET", "/param")][3])
    assert r[("GET", "/ping2")][3] is not None and r[("POST", "/ping3")][3] is not None


def test_dancer_method_list_and_regex_listed():
    r = {(x[0], x[1]): x for x in perl.routes(os.path.join(EX, "dancer"))}
    assert ("GET", "/both") in r and ("POST", "/both") in r and ("PUT", "/both") not in r
    # anchored simple regex: served with a placeholder; unanchored: listed only
    assert ("GET", "/re/:n") in r and r[("GET", "/re/:n")][3] is not None
    assert "_nd(c)" in r[("GET", "/re/:n")][3][1]
    assert any("loose" in m and "regex route" in m for m in perl.MISSING)
    assert not any("/re/" in m for m in perl.MISSING)


def test_flask_defaults_and_trailing_slash_308():
    rts = pyweb.routes(os.path.join(EX, "flask"))
    r = {(x[0], x[1]): x for x in rts}
    assert ("GET", "/users/") in r and ("GET", "/users/page/:page") in r
    assert '"page"' in r[("GET", "/users/")][3][1] and "1i64" in r[("GET", "/users/")][3][1]
    import tempfile
    d = tempfile.mkdtemp()
    pyweb.write(os.path.join(EX, "flask"), d)
    main = open(os.path.join(d, "src", "main.rs"), encoding="utf-8").read()
    assert "strict_slashes(true)" in main
    assert '/// GET /users <-' in main and '/// GET /dir <-' in main and "PERMANENT_REDIRECT" in main
    assert '/// GET /slash <-' in main  # strict_slashes=False: bare form served by the view itself


def test_flask_defaults_redirect_and_dancer_regex_reaxt():
    rts = {(x[0], x[1]): x for x in pyweb.routes(os.path.join(EX, "flask"))}
    code = rts[("GET", "/users/page/:page")][3][1]
    assert "PERMANENT_REDIRECT" in code and '"/users/"' in code and "Some(1)" in code
    from torporea import reaxt_bridge
    _, lit = reaxt_bridge.collect(os.path.join(EX, "dancer"))
    e = lit[("GET", "/re/:n")]
    assert e.checks and e.checks[0][0] == "n"


def test_dancer_regex_rest_and_split_segment():
    r = {(x[0], x[1]): x for x in perl.routes(os.path.join(EX, "dancer"))}
    assert ("GET", "/files/*p") in r and r[("GET", "/files/*p")][3] is not None
    sp = r[("GET", "/span/:_g2")][3][1]
    assert 'params.0.insert("a"' in sp and 'starts_with("-")' in sp and 'starts_with(".txt")' in sp
    assert perl.FIELDS[("GET", "/span/:_g2", "app.pl")] == ["a", "b"]  # Reaxt: one input per piece
    assert ("GET", "/files/*p", "app.pl") in perl.NODES


def test_flask_string_defaults_decoded():
    r = {(x[0], x[1]): x for x in pyweb.routes(os.path.join(EX, "flask"))}
    assert 'form_decode' in r[("GET", "/lang/:code")][3][1] and 'Some("ja jp")' in r[("GET", "/lang/:code")][3][1]


def test_mojo_restrictions_and_unicode_digits():
    r = {(x[0], x[1]): x for x in perl.routes(os.path.join(EX, "mojolicious"))}
    assert "_nd(c)" in r[("GET", "/num/:id")][3][1]
    assert 'matches!(v.as_str(), "csv" | "json")' in r[("GET", "/fmt/:kind")][3][1]
    assert "(0x660, 0x669)" in perl.ND_FN  # Arabic-Indic digits are \\d in Perl


def test_perl_word_table_invalid_utf8_and_qr_modifiers():
    r = {(x[0], x[1]): x for x in perl.routes(os.path.join(EX, "dancer"))}
    assert "_w(c)" in r[("GET", "/word/:w")][3][1] and "(ok || c.is_ascii())" in r[("GET", "/word/:w")][3][1]
    assert "c.is_ascii_digit()" in r[("GET", "/ascii/:d")][3][1] and "_nd(c)" not in r[("GET", "/ascii/:d")][3][1]
    docs = [k for k in r if k[1].startswith("/:_g")]
    assert docs and "_istarts(rest, \"Docs\")" in r[docs[0]][3][1]
    assert not any(k[1].startswith("/multi") for k in r)  # /s is not translated
    assert any("multi" in m for m in perl.MISSING)
    # \w covers combining marks (Mn) and connector punctuation; not ½ (No)
    import unicodedata
    assert "0x300" in perl.W_FN.lower() or "(0x300," in perl.W_FN
    m = {(x[0], x[1]): x for x in perl.routes(os.path.join(EX, "mojolicious"))}
    assert "c.is_ascii_digit()" in m[("GET", "/anum/:id")][3][1]
    assert "(ok || c.is_ascii())" not in m[("GET", "/w/:name")][3][1]  # Mojolicious: unicode_strings
