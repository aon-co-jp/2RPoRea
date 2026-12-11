from flask import Blueprint, abort, make_response, request

admin = Blueprint("admin", __name__, url_prefix="/admin")
reports = Blueprint("reports", __name__, url_prefix="/reports")


@admin.before_request
def admin_only():
    if request.headers.get("X-Role") != "admin":
        abort(403, "admins only")


@reports.get("/daily")
def daily():
    return make_response({"report": "daily"}, 200, {"X-Report": "1"})


def health():
    return make_response("ok", 200)


admin.register_blueprint(reports)
admin.add_url_rule("/health", "health", health, methods=["GET"])
