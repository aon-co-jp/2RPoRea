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
