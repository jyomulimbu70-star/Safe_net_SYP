from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect, CSRFError
from werkzeug.exceptions import HTTPException

from config import Config

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()


@login_manager.unauthorized_handler
def unauthorized():
    # An API answers with JSON, never with a redirect to a login page.
    return jsonify(error="Please log in to continue."), 401


_HTTP_MESSAGES = {
    400: "Bad request.",
    401: "Please log in to continue.",
    403: "You do not have permission to do that.",
    404: "Not found.",
    405: "Method not allowed.",
    413: "Request is too large.",
}


def create_app(config_class=Config):
    # static_folder=None: the backend serves no static files of its own and has no templates.
    app = Flask(__name__, static_folder=None)
    app.config.from_object(config_class)

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    from app.auth.routes import auth_bp
    from app.admin.routes import admin_bp
    from app.main import main_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")
    app.register_blueprint(main_bp)

    @app.errorhandler(CSRFError)
    def handle_csrf_error(e):
        return jsonify(error="Security token missing or expired. Refresh the page and try again."), 400

    @app.errorhandler(HTTPException)
    def handle_http_error(e):
        if request.path.startswith("/api/"):
            return jsonify(error=_HTTP_MESSAGES.get(e.code, e.name)), e.code
        return e

    @app.after_request
    def add_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"  # never cache account data
        return response

    return app
