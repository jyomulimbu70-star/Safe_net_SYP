import os

from flask import Blueprint, jsonify, current_app, send_from_directory, abort
from flask_wtf.csrf import generate_csrf

from app.models import Village

main_bp = Blueprint("main", __name__)


# ---------- small public API endpoints ----------

@main_bp.route("/api/csrf")
def get_csrf_token():
    """The frontend sends this token back in the X-CSRFToken header on every POST."""
    return jsonify(csrf_token=generate_csrf())


@main_bp.route("/api/villages")
def list_villages():
    """Public: the register page needs the village list before anyone is logged in."""
    villages = Village.query.order_by(Village.name).all()
    return jsonify(villages=[v.to_dict() for v in villages])


# ---------- serve the separate frontend/ folder ----------
# Serving it from the same address as the API keeps the login cookie and CSRF
# protection simple. The backend has no HTML of its own: it only hands out the
# plain files that live in frontend/.

def _frontend_dir():
    default = os.path.join(current_app.root_path, "..", "..", "frontend")
    return os.path.abspath(current_app.config.get("FRONTEND_DIR") or default)


@main_bp.route("/")
def index():
    return send_from_directory(_frontend_dir(), "index.html")


@main_bp.route("/<path:filename>")
def frontend_file(filename):
    if filename.startswith("api/"):
        abort(404)
    return send_from_directory(_frontend_dir(), filename)  # blocks ../ path tricks
