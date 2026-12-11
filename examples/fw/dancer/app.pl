package App;
use Dancer2;
set serializer => 'JSON';

get '/' => sub { 'Welcome' };
get '/hello/:name' => sub { return 'Hello, ' . route_parameters->get('name') . '!' };
get '/items/:id' => sub { return { id => route_parameters->get('id'), q => query_parameters->get('q') } };
get '/search' => sub { my $t = query_parameters->get('q'); return { q => $t } };
post '/items' => sub { status 201; return 'created' };
get '/status' => sub { return { ok => 1, tags => ['a', 'b'], nil => undef } };
get '/gone' => sub { status 410; return 'Gone' };
get '/db' => sub { return database->quick_select('t', {}) };
post '/data' => sub { return { who => request->data->{who}, n => body_parameters->get('n') } };
post '/form' => sub { status 201; return { title => body_parameters->get('title'), kind => 'form' } };
any '/anyd' => sub { return { who => request->data->{who} } };
get qr{^/re/(\d+)$} => sub { my ($n) = splat; return { n => $n } };
get qr{/loose/(\w+)} => sub { return "loose" };
get qr{^/files/(.+)$} => sub { my ($p) = splat; return "file " . $p };
get qr{^/span/(\d+)-(\w+)\.txt$} => sub { my ($a, $b) = splat; return { from => $a, tag => $b } };
any ['get', 'post'] => '/both' => sub { 'both' };
prefix '/v' => sub {
  get '/info' => sub { return { scope => 'v' } };
};
prefix '/w';
get '/ping' => sub { 'w-pong' };
prefix undef;
get '/after' => sub { 'after' };
1;
