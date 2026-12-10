from torporea.detect import scan
from torporea.perl import routes, translate

MOJO = """#!/usr/bin/env perl
use Mojolicious::Lite -signatures;

# get '/ignored' => sub { };
get '/' => sub {
  my $c = shift;
  $c->render(text => 'Welcome');
};
get '/hello/:name' => sub {
  my $c = shift;
  $c->render(text => 'Hello, ' . $c->param('name') . '!');
};
get '/api/status' => sub ($c) {
  $c->render(json => {ok => 1, tags => ['a', "b"], nil => undef});
};
post '/users' => sub {
  my $c = shift;
  my $u = $c->req->json;
  $c->render(json => $u);
};
patch '/greet/:name' => sub {
  my $c = shift;
  my $g = 'Hi ' . $c->param('name');
  my $msg = $g . '!';
  $c->render(text => $msg);
};
app->start;
"""
DANCER = """package App;
use Dancer2;
get '/d/<id>' => sub { return 'item ' . route_parameters->get('id'); };
del '/d/:id' => sub { database->quick_delete('t', {id => param('id')}); return 'ok' };
any '/ping' => sub { 'pong' };
1;
"""


def make(tmp_path):
    (tmp_path / "app.pl").write_text(MOJO, encoding="utf-8")
    (tmp_path / "lib").mkdir()
    (tmp_path / "lib" / "App.pm").write_text(DANCER, encoding="utf-8")
    return str(tmp_path)


def test_detect(tmp_path):
    fws = {(f.framework, f.language) for f in scan(make(tmp_path))}
    assert ("mojolicious", "perl") in fws and ("dancer", "perl") in fws


def test_routes(tmp_path):
    rs = {(m, p): tr for m, p, _, tr, _ in routes(make(tmp_path))}
    assert ("GET", "/ignored") not in rs
    assert rs[("GET", "/")] == ("text", [("lit", "Welcome")])
    assert rs[("GET", "/hello/:name")][0] == "raw" and '"Hello, "' in rs[("GET", "/hello/:name")][1] and "form_decode" in rs[("GET", "/hello/:name")][1]
    assert rs[("GET", "/api/status")] == ("json", {"ok": 1, "tags": ["a", "b"], "nil": None})
    assert rs[("POST", "/users")] is None
    assert rs[("GET", "/d/:id")][0] == "raw" and '"item "' in rs[("GET", "/d/:id")][1]
    assert rs[("DELETE", "/d/:id")] is None
    assert rs[("PUT", "/ping")] == ("text", [("lit", "pong")])


def test_translate_rejects():
    assert translate('return "hi $name";', []) is None
    assert translate("$c->render(text => 'x', status => 201)", []) == ("status", 201, ("text", [("lit", "x")]))
    assert translate("$c->render(text => 'x', layout => 'a')", []) is None
    assert translate("return uc('a');", []) is None


def test_locals_and_patch(tmp_path):
    rs = {(m, p): tr for m, p, _, tr, _ in routes(make(tmp_path))}
    code = rs[("PATCH", "/greet/:name")][1]
    assert '"Hi "' in code and 'params.get("name")' in code and '"!"' in code


def test_locals_rejects():
    assert translate("my $x = uc('a'); $c->render(text => $x)", []) is None
    assert translate("my $x = 'a'; $c->render(text => $y)", []) is None
    assert translate("$x = 'a'; $c->render(text => $x)", []) is None
