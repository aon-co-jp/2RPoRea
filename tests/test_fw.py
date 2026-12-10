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
        "@app.get('/i')\ndef i():\n    if request.args.get('a'):\n        return 'a'\n    return 'b'\n", encoding="utf-8")
    rs = _by(pyweb.routes(str(tmp_path)))
    assert all(v is None for v in rs.values()) and len(rs) == 5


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
