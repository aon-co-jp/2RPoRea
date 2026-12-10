from bottle import Bottle, abort, request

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
