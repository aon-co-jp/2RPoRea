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
get '/gone' => sub ($c) { $c->render(text => 'Gone', status => 410) };
get '/db' => sub ($c) { $c->render(json => $c->app->db->rows) };
post '/form' => sub ($c) {
  $c->render(json => {title => $c->param('title'), kind => 'form'}, status => 201);
};
post '/api/echo' => sub ($c) { $c->render(json => {n => $c->req->json->{n}}) };
app->start;
