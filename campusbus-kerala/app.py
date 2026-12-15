"""CampusBus Kerala Flask application factory and entry point."""

import hmac
import os
import secrets
from flask import Flask, abort, render_template, request, session

from config import Config
from models.db import close_db, init_db


def _generate_csrf_token() -> str:
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def _validate_csrf() -> None:
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("_csrf_token", "")
        submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token") or ""
        if not expected or not submitted or not hmac.compare_digest(expected, submitted):
            abort(400, description="Invalid or missing CSRF token.")


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the standalone CampusBus Kerala Flask app."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.config["INSTANCE_DIR"], exist_ok=True)
    app.teardown_appcontext(close_db)
    app.before_request(_validate_csrf)

    @app.context_processor
    def inject_globals():
        return {"csrf_token": _generate_csrf_token}

    from routes.public import public_bp
    from routes.admin import admin_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(admin_bp)

    @app.errorhandler(400)
    def bad_request(err):
        return render_template("error.html", code=400, title="Bad Request", message=str(err.description)), 400

    @app.errorhandler(403)
    def forbidden(err):
        return render_template("error.html", code=403, title="Access Denied", message=str(err.description)), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("error.html", code=404, title="Page Not Found", message="Page not found."), 404

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("error.html", code=500, title="Server Error", message="Unexpected error."), 500

    return app


if __name__ == "__main__":
    application = create_app()
    if not Config.DATABASE_PATH.exists():
        init_db(Config.DATABASE_PATH)
    application.run(debug=False, host="127.0.0.1", port=5001)
