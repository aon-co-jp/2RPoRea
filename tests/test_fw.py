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
    assert "let p_item_id: i64" in item and "NOT_FOUND" in item and "wrapping_add" in item and 'q.get("q")' in item
    search = rs[("GET", "/search")][1]
    assert "parse::<i64>().ok()).unwrap_or(1i64)" in search and '"page "' in search
    create = rs[("POST", "/items")][1]
    assert "from_u16(201)" in create and '"x-kind"' in create
    assert rs[("GET", "/status")] == ("json", {"ok": True, "tags": ["a", "b"], "nil": None})
    assert "from_u16(410)" in rs[("GET", "/gone")][1]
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
        assert rs[("POST", "/items")] == ("status", 201, ("text", [("lit", "created")]))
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
    assert 'bjson.get("n")' in echo and "UNSUPPORTED_MEDIA_TYPE" in echo and "from_u16(422)" in echo
    assert 'bform.get("title")' in rs[("POST", "/form")][1]
    # Bottle request.json has no 415 check (Bottle gives None for non-JSON bodies)
    assert "UNSUPPORTED_MEDIA_TYPE" not in _by(pyweb.routes(os.path.join(EX, "bottle")))[("POST", "/api/echo")][1]
    # Flask JSON keys are sorted, Bottle keeps source order
    assert rs[("POST", "/form")][1].index('"kind"') < rs[("POST", "/form")][1].index('"title"')
    b = _by(pyweb.routes(os.path.join(EX, "bottle")))[("POST", "/form")][1]
    assert b.index('"title"') < b.index('"kind"')


def test_perl_bodies():
    m = _by(perl.routes(os.path.join(EX, "mojolicious")))
    assert 'input.get("n")' in m[("POST", "/api/echo")][1]
    d = _by(perl.routes(os.path.join(EX, "dancer")))
    assert d[("POST", "/form")][0] == "status" and 'input.get("title")' in d[("POST", "/form")][2][1]


def test_reaxt_actions(tmp_path):
    from torporea.reaxt_bridge import collect
    routes, lit = collect(os.path.join(EX, "flask"))
    assert ("flask", "GET", "/db", "app.py") in routes
    assert lit[("GET", "/")].value == "Welcome" and lit[("GET", "/gone")].status == 410
    assert ("GET", "/greet") not in lit and ("GET", "/db") not in lit
    out = tmp_path / "o"
    assert run(os.path.join(EX, "mojolicious"), str(out), rpoem_path="F:/RPoem") == 0
    main = (out / "reaxt-server" / "src" / "main.rs").read_text(encoding="utf-8")
    assert '"GetStatus"' in main and "Denied::new(410" in main and "TODO: port GET /db" in main
