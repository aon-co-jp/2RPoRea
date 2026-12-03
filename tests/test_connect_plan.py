from torporea.connect_plan import proto, rpcs
from torporea.convert import run


def test_names_params_and_collisions():
    items = rpcs([("GET", "/users/:id", "a.js"), ("GET", "/users/{id}", "b.php"), ("DELETE", "/users/<int:id>", "c.py"), ("GET", "/", "a.js")])
    assert [r["rpc"] for r in items] == ["GetUsersById", "GetUsersById2", "DeleteUsersById", "GetRoot"]
    text = proto(items)
    assert "rpc GetUsersById(GetUsersByIdRequest) returns (GetUsersByIdResponse);" in text
    assert "string id = 1;" in text


def test_convert_writes_plan(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "package.json").write_text('{"dependencies": {"express": "5"}}', encoding="utf-8")
    (src / "a.js").write_text("app.get('/items/:id', (req, res) => res.json({a: 1}))\n", encoding="utf-8")
    out = tmp_path / "out"
    run(str(src), str(out))
    assert "POST /app.Api/GetItemsById" in (out / "CONNECT_PLAN.md").read_text(encoding="utf-8")
    assert (out / "api.proto").exists()


def test_version_segment_is_dropped():
    assert rpcs([("GET", "/api/v1/items", "a")])[0]["rpc"] == "GetApiItems"
