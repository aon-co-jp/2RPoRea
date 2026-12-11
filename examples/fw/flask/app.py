from flask import Flask, Response, abort, jsonify, redirect, request, url_for

app = Flask(__name__)


@app.route("/")
def index():
    return "Welcome"


@app.get("/hello/<name>")
def hello(name):
    return f"Hello, {name}!"


@app.route("/items/<int:item_id>")
def item(item_id):
    q = request.args.get("q")
    return jsonify(id=item_id, next=item_id + 1, q=q)


@app.get("/search")
def search():
    term = request.args.get("q", "")
    page = request.args.get("page", 1, type=int)
    return {"q": term, "page": page, "label": "page " + str(page)}


@app.route("/items", methods=["POST"])
def create():
    return "created", 201, {"X-Kind": "item"}


@app.get("/status")
def status():
    return jsonify({"ok": True, "tags": ["a", "b"], "nil": None})


@app.get("/gone")
def gone():
    abort(410)


@app.get("/db")
def db():
    rows = load_rows()
    return jsonify(rows)


@app.get("/greet")
def greet():
    name = request.args.get("name")
    if not name:
        return jsonify(error="name required"), 400
    if name == "admin":
        abort(403)
    return f"Hi {name}"


@app.post("/form")
def form():
    title = request.form.get("title", "untitled")
    return {"title": title, "kind": "form"}, 201


@app.post("/api/echo")
def echo():
    data = request.get_json()
    n = data.get("n")
    if n:
        return jsonify(n=n, msg=data.get("msg"))
    return jsonify(n=None), 422


@app.post("/score")
def score():
    data = request.get_json()
    if data.get("level") == 3:
        return f"max for {data.get('user')}"
    return f"level for {data.get('user')}"


from views import api  # noqa: E402

app.register_blueprint(api, url_prefix="/api")

from admin import admin  # noqa: E402

app.register_blueprint(admin)


@app.errorhandler(403)
def forbidden(e):
    return {"error": "no entry"}, 403


@app.errorhandler(404)
def not_found(e):
    return {"error": "no such page"}, 404


class ShopError(Exception):
    pass


class OutOfStock(ShopError):
    pass


@app.errorhandler(ShopError)
def shop_error(e):
    return {"error": "shop"}, 409


class Teapot(Exception):
    pass


@app.errorhandler(Teapot)
def teapot(e):
    return {"error": str(e)}, 418


@app.errorhandler(410)
def gone_page(e):
    return {"code": e.code, "name": e.name}, 410


@app.get("/tea")
def tea():
    raise Teapot("short and stout")


@app.get("/buy/<int:n>")
def buy(n):
    if n == 0:
        raise OutOfStock()
    if n == 13:
        raise ValueError("unlucky")
    return {"bought": n}


@app.teardown_request
def close_db(exc):
    print("closing db", exc)


@app.after_request
def stamp(resp):
    resp.headers["X-App"] = "flask-sample"
    return resp


@app.get("/home")
def home():
    return redirect(url_for("status"))


@app.get("/legacy")
def legacy():
    return redirect("/home", 301)


@app.get("/to-report")
def to_report():
    return redirect(url_for("admin.reports.daily"))


@app.get("/plain")
def plain():
    return Response("just text", mimetype="text/plain")


@app.get("/csv")
def csv():
    return Response("a,b\n1,2\n", 201, content_type="text/csv; charset=utf-8")


@app.get("/slash/", strict_slashes=False)
def slash():
    return "slash"


@app.get("/dir/")
def directory():
    return "dir"


@app.route("/users/", defaults={"page": 1})
@app.route("/users/page/<int:page>")
def users(page):
    return {"page": page, "next": page + 1}


@app.route("/lang/", defaults={"code": "ja jp"})
@app.route("/lang/<code>")
def lang(code):
    return "lang " + code
