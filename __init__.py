"""Flask application factory for the IT Helpdesk web UI."""

from __future__ import annotations

from flask import Flask


def create_app(secret_key: str = "it-helpdesk-local-dev-key") -> Flask:
    """Create and configure the Flask app."""
    app = Flask(__name__, template_folder="templates", static_folder="static")

    # Secret key only used for flash messages — this is a local-only tool
    app.secret_key = secret_key

    from it_helpdesk.web import routes
    routes.register(app)

    return app
