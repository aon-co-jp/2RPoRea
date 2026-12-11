from bottle import Bottle, abort, request, response

app = Bottle()


@app.route("/")
def index():
    return "Welcome"


@app.get("/hello/<name>")
def hello(name):
    return "Hello, " + name + "!"


@app.get("/items/<item_id:int>")
def item(item_id):
    q = request.query.get("q")
    return {"id": item_id, "next": item_id + 1, "q": q}


@app.get("/search")
def search():
    term = request.query.q
    return {"q": term}


@app.post("/items")
def create():
    return "created"


@app.get("/status")
def status():
    return {"ok": True, "tags": ["a", "b"], "nil": None}


@app.get("/gone")
def gone():
    abort(410, "Gone away")


@app.get("/db")
def db():
    return {"rows": load_rows()}


@app.get("/greet")
def greet():
    name = request.query.get("name")
    if not name:
        abort(400, "name required")
    elif name == "admin":
        abort(403, "no")
    return "Hi " + name


@app.post("/form")
def form():
    title = request.forms.get("title", "untitled")
    return {"title": title, "kind": "form"}


@app.post("/api/echo")
def echo():
    n = request.json.get("n")
    return {"n": n}


sub = Bottle()


@sub.hook("before_request")
def sub_gate():
    if request.query.get("k") != "1":
        abort(403, "k required")


@app.hook("after_request")
def stamp():
    response.set_header("X-App", "bottle-sample")


@sub.get("/hi")
def sub_hi():
    return "sub hi"


app.mount("/sub", sub)

extra = Bottle()


@extra.get("/extra")
def extra_route():
    return "extra"


app.merge(extra)


def need_key(callback):
    """Bottle plugin: rejects requests without ?key=k1 and tags the response."""
    def wrapper(*args, **kwargs):
        if request.query.get("key") != "k1":
            abort(401, "key required")
        rv = callback(*args, **kwargs)
        response.set_header("X-Plugin", "need_key")
        return rv
    return wrapper


@app.get("/guarded", apply=[need_key])
def guarded():
    return "inside"


@app.get("/skipped", apply=[need_key], skip=[need_key])
def skipped():
    return "open"


class StampPlugin:
    """Bottle class plugin (api 2): tags every response that returns normally."""
    name = "stamp"
    api = 2

    def setup(self, app):
        pass

    def apply(self, callback, route):
        def wrapper(*args, **kwargs):
            rv = callback(*args, **kwargs)
            response.set_header("X-Stamp", "yes")
            return rv
        return wrapper


@app.get("/stamped", apply=[StampPlugin()])
def stamped():
    return "stamped"


@app.get("/unstamped", apply=[StampPlugin()], skip=["stamp"])
def unstamped():
    return "plain"


@app.route("/param", method=["GET", "POST"])
def param():
    return "p=" + request.params.get("p", "none")


def ping_view():
    return "pong"


app.route("/ping2", "GET", ping_view)
app.post("/ping3", callback=ping_view)
