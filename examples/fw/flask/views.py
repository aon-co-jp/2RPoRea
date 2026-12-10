from flask import Blueprint, jsonify, request
from flask.views import MethodView

api = Blueprint("api", __name__, url_prefix="/old")


@api.get("/ping")
def ping():
    return {"pong": True}


class Note(MethodView):
    def get(self, note_id):
        return {"id": note_id, "mode": request.args.get("mode", "full")}

    def delete(self, note_id):
        return "", 204


api.add_url_rule("/notes/<int:note_id>", view_func=Note.as_view("note"))


@api.before_request
def check_token():
    if request.headers.get("X-Token") != "t1":
        return jsonify(error="bad token"), 401


@api.get("/whoami")
def whoami():
    return {"agent": request.headers.get("User-Agent", "unknown")}


@api.post("/data")
def data():
    body = request.get_json()
    return {"got": body.get("v")}
