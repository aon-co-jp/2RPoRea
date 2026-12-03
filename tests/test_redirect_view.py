from torporea import php


def test_redirect_with_input(tmp_path):
    d = tmp_path / "routes"
    d.mkdir()
    (tmp_path / "resources" / "views").mkdir(parents=True)
    (tmp_path / "resources" / "views" / "a.blade.php").write_text("<h1>x</h1>", encoding="utf-8")
    (d / "web.php").write_text("""<?php
Route::post('/s', function () { return redirect('/a')->withInput(); });
Route::get('/c', function () { return view('a'); });
Route::get('/f', fn () => view('a'));
""", encoding="utf-8")
    got = {r[1]: r[3] for r in php.routes(str(tmp_path))}
    assert got["/s"] == ("goto", "/a", ("back", "input"))
    assert got["/c"] is not None and got["/f"] is not None
    code = php.render_main(php.routes(str(tmp_path)))
    assert "flash_old_cookie" in code and "back_referer" in code


def test_composer_detects_laravel(tmp_path):
    from torporea.detect import scan
    (tmp_path / "composer.json").write_text('{"require":{"laravel/framework":"^11.0"}}', encoding="utf-8")
    assert [f.framework for f in scan(str(tmp_path))] == ["laravel"]


def test_view_with_literal_data_and_controller(tmp_path):
    (tmp_path / "routes").mkdir()
    (tmp_path / "resources" / "views").mkdir(parents=True)
    (tmp_path / "app").mkdir()
    (tmp_path / "resources" / "views" / "a.blade.php").write_text("<h1>{{ $name }}</h1>", encoding="utf-8")
    (tmp_path / "app" / "PageController.php").write_text(
        "<?php class PageController { public function show() { return view('a', ['name' => 'ctl']); } }", encoding="utf-8")
    (tmp_path / "routes" / "web.php").write_text("""<?php
Route::get('/d', function () { return view('a', ['name' => '<b>']); });
Route::get('/e', fn () => view('a', ['name' => 'x']));
Route::get('/w', function () { return view('a')->with('name', 'y'); });
Route::get('/c', [PageController::class, 'show']);
Route::get('/dyn', function () { return view('a', ['name' => time()]); });
""", encoding="utf-8")
    got = {r[1]: str(r[3]) for r in php.routes(str(tmp_path))}
    assert "&lt;b&gt;" in got["/d"]
    for path, word in (("/e", "x"), ("/w", "y"), ("/c", "ctl")):
        assert "<h1>%s</h1>" % word in got[path]
    assert got["/dyn"] == "None"


def test_view_with_route_parameter(tmp_path):
    (tmp_path / "routes").mkdir()
    (tmp_path / "resources" / "views").mkdir(parents=True)
    (tmp_path / "resources" / "views" / "a.blade.php").write_text("<h1>{{ $name }}</h1>", encoding="utf-8")
    (tmp_path / "resources" / "views" / "raw.blade.php").write_text("<h1>{!! $name !!}</h1>", encoding="utf-8")
    (tmp_path / "routes" / "web.php").write_text("""<?php
Route::get('/p/{n}', function ($n) { return view('a', ['name' => $n]); });
Route::get('/r/{n}', function ($n) { return view('raw', ['name' => $n]); });
""", encoding="utf-8")
    got = {r[1]: r[3] for r in php.routes(str(tmp_path))}
    assert ("param_esc", "n") in got["/p/:n"][1]
    assert got["/r/:n"] is None
    code = php.render_main(php.routes(str(tmp_path)))
    assert "fn form_decode" in code and "&lt;" in code
