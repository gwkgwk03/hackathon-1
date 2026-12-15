"""CampusOne Flask application factory and entry point."""

import os
from pathlib import Path
from flask import Flask, render_template

from config import Config
from database import close_db, init_db
from services.security import generate_csrf_token, validate_csrf


def create_app(test_config: dict | None = None) -> Flask:
    """Create and configure the unified CampusOne Flask application."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    # Ensure instance and upload folders exist
    os.makedirs(app.config["INSTANCE_DIR"], exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    if not app.config.get("TESTING") and not Path(app.config["DATABASE_PATH"]).exists():
        from database.seed import seed_database

        seed_database(Path(app.config["DATABASE_PATH"]))

    # Register DB lifecycle and CSRF protection
    app.teardown_appcontext(close_db)
    app.before_request(validate_csrf)

    @app.context_processor
    def inject_globals():
        return {"csrf_token": generate_csrf_token}

    # Register blueprints
    from blueprints.auth import auth_bp
    from blueprints.hub import hub_bp
    from blueprints.campusfix import campusfix_bp
    from blueprints.campusbus import campusbus_bp
    from blueprints.skill_exchange import skill_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(hub_bp)
    app.register_blueprint(campusfix_bp, url_prefix="/fix")
    app.register_blueprint(campusbus_bp, url_prefix="/bus")
    app.register_blueprint(skill_bp, url_prefix="/skills")

    # Safe HTTP error handlers (no stack traces exposed to users)
    @app.errorhandler(400)
    def bad_request(err):
        return render_template("error.html", code=400, title="Bad Request", message=str(err.description)), 400

    @app.errorhandler(403)
    def forbidden(err):
        return render_template("error.html", code=403, title="Access Denied", message=str(err.description)), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("error.html", code=404, title="Page Not Found", message="The requested page could not be found."), 404

    @app.errorhandler(413)
    def payload_too_large(_err):
        return render_template("error.html", code=413, title="File Too Large", message="Uploaded file exceeds the 2 MB limit."), 413

    @app.errorhandler(500)
    def server_error(_err):
        return render_template("error.html", code=500, title="Server Error", message="An unexpected error occurred. Please try again."), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=False, host="127.0.0.1", port=5000)
