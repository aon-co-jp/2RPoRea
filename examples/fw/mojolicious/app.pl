#!/usr/bin/env perl
use Mojolicious::Lite -signatures;

get '/' => sub ($c) { $c->render(text => 'Welcome') };
get '/hello/:name' => sub ($c) {
  $c->render(text => 'Hello, ' . $c->param('name') . '!');
};
get '/items/:id' => sub ($c) {
  $c->render(json => {id => $c->param('id'), q => $c->param('q')});
};
get '/search' => sub ($c) {
  my $term = $c->param('q');
  $c->render(json => {q => $term, label => 'search: ' . $term});
};
post '/items' => sub ($c) { $c->render(text => 'created', status => 201) };
get '/status' => sub ($c) { $c->render(json => {ok => 1, tags => ['a', 'b'], nil => undef}) };
get '/num/:id' => [id => qr/\d+/] => sub ($c) { $c->render(json => {id => $c->param('id')}) };
get '/anum/:id' => [id => qr/\d+/a] => sub ($c) { $c->render(text => 'anum ' . $c->param('id')) };
get '/w/:name' => [name => qr/\w+/] => sub ($c) { $c->render(text => 'w ' . $c->param('name')) };
get '/fmt/:kind' => [kind => ['csv', 'json']] => sub ($c) { $c->render(text => 'kind ' . $c->param('kind')) };
get '/gone' => sub ($c) { $c->render(text => 'Gone', status => 410) };
get '/db' => sub ($c) { $c->render(json => $c->app->db->rows) };
post '/form' => sub ($c) {
  $c->render(json => {title => $c->param('title'), kind => 'form'}, status => 201);
};
post '/api/echo' => sub ($c) { $c->render(json => {n => $c->req->json->{n}}) };
group {
  under '/admin';
  get '/' => sub ($c) { $c->render(text => 'admin home') };
  get '/users/:id' => sub ($c) { $c->render(json => {user => $c->param('id')}) };
};
group {
  under '/secret' => sub ($c) { return $c->session('ok') };
  get '/data' => sub ($c) { $c->render(text => 'secret') };
};
post '/hi' => sub ($c) { $c->render(text => 'hi ' . $c->req->json->{who}) };
group {
  under '/vip' => sub ($c) {
    return 1 if $c->req->headers->header('X-Token') eq 't1';
    $c->render(json => {error => 'denied'}, status => 401);
    return undef;
  };
  get '/hello' => sub ($c) { $c->render(text => 'vip ' . $c->param('who')) };
};
group {
  under '/key' => sub ($c) { return 1 unless $c->param('k') ne 'ok'; return; };
  get '/x' => sub ($c) { $c->render(text => 'key ok') };
};
group {
  under '/two' => sub ($c) {
    return 1 if $c->req->headers->header('X-Token') eq 't1';
    $c->render(json => {error => 'outer'}, status => 401);
    return undef;
  };
  group {
    under '/in' => sub ($c) { return 1 if $c->param('k') eq 'ok'; return; };
    get '/z' => sub ($c) { $c->render(text => 'two gates') };
  };
};
group {
  under '/me' => sub ($c) {
    $c->stash(user => $c->param('u'), role => 'member');
    return 1 unless $c->param('key') ne 'k1';
    $c->render(text => 'login first', status => 401);
    return undef;
  };
  get '/info' => sub ($c) { $c->render(json => {user => $c->stash('user'), role => $c->stash('role'), plan => $c->stash('plan')}) };
  get '/who' => sub ($c) { $c->render(text => 'who ' . $c->stash('nick')) };
};
group {
  under '/blank' => sub ($c) { return 1 if $c->param('m') eq ''; return; };
  get '/x' => sub ($c) { $c->render(text => 'blank ok') };
};
app->start;
