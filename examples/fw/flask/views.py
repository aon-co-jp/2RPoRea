from flask import Blueprint, request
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
