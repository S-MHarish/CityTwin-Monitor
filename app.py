"""Flask application factory and development entry point for CityTwin AI."""

import json
import logging
import traceback
import time
import uuid

from flask import Flask, g, request, send_from_directory
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from backend.routes.agent_routes import agent_bp
from backend.routes.city_routes import city_bp
from backend.routes.data_routes import data_bp
from backend.routes.energy_routes import energy_bp
from backend.routes.flood_routes import flood_bp
from backend.routes.operations_routes import operations_bp
from backend.routes.system_routes import system_bp
from backend.routes.traffic_routes import traffic_bp
from backend.services.operations_service import record_error, record_request
from backend.utils.response import error_response
from config import Config, get_config

_SENSITIVE_VALUES = {
    value for value in (Config.SECRET_KEY, Config.SUPABASE_KEY, Config.GEMINI_API_KEY)
    if value and len(value) >= 8
}


class _JsonLogFormatter(logging.Formatter):
    """Emit one JSON object per log event, redacting configured secrets."""

    def format(self, record):
        message = record.getMessage()
        exception = None
        if record.exc_info:
            exception = "".join(traceback.format_tb(record.exc_info[2]))
            exception += f"{type(record.exc_info[1]).__name__}: [message redacted]"
        for secret in _SENSITIVE_VALUES:
            message = message.replace(secret, "[REDACTED]")
            if exception:
                exception = exception.replace(secret, "[REDACTED]")
        payload = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "message": message,
            "request_id": getattr(record, "request_id", None),
        }
        if exception:
            payload["exception"] = exception
        return json.dumps(payload, ensure_ascii=True)


def _configure_logging(app: Flask) -> None:
    """Configure JSON logs once for the current process."""
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, app.config["LOG_LEVEL"], logging.INFO))
    _SENSITIVE_VALUES.update(
        value for value in (
            app.config.get("SECRET_KEY"),
            app.config.get("SUPABASE_KEY"),
            app.config.get("GEMINI_API_KEY"),
        )
        if value and len(value) >= 8
    )
    if not any(getattr(handler, "_citytwin_json", False) for handler in root_logger.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(_JsonLogFormatter())
        handler._citytwin_json = True
        root_logger.addHandler(handler)
    app.logger.handlers = []
    app.logger.propagate = True


def create_app(config_object=None) -> Flask:
    """Create the Flask app with a named environment configuration."""
    selected_config = config_object or get_config()
    app = Flask(
        __name__,
        static_folder=getattr(selected_config, "FRONTEND_DIR", Config.FRONTEND_DIR),
        static_url_path="",
    )
    app.config.from_object(selected_config)

    if app.config["ENV"] == "production":
        if (
            not isinstance(app.config["SECRET_KEY"], str)
            or len(app.config["SECRET_KEY"]) < 32
            or app.config["SECRET_KEY"] == "dev-insecure-fallback-key-change-in-prod"
        ):
            raise RuntimeError("A SECRET_KEY of at least 32 characters is required for production.")
        if "*" in app.config["CORS_ORIGINS"]:
            raise RuntimeError("Wildcard CORS_ORIGINS is not permitted in production.")
        app.config["DEBUG"] = False

    _configure_logging(app)
    app.config["MAX_CONTENT_LENGTH"] = max(1, int(app.config["MAX_CONTENT_LENGTH"]))
    app.config["SESSION_COOKIE_SECURE"] = bool(app.config["SESSION_COOKIE_SECURE"])
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    allowed_origins = app.config["CORS_ORIGINS"]
    CORS(app, resources={
        r"/api/*": {"origins": allowed_origins},
        r"/health": {"origins": allowed_origins},
        r"/ready": {"origins": allowed_origins},
    })

    app.register_blueprint(system_bp)
    app.register_blueprint(operations_bp)
    app.register_blueprint(city_bp)
    app.register_blueprint(data_bp)
    app.register_blueprint(traffic_bp)
    app.register_blueprint(flood_bp)
    app.register_blueprint(energy_bp)
    app.register_blueprint(agent_bp)

    @app.before_request
    def begin_request():
        g.request_id = uuid.uuid4().hex
        g.request_started_at = time.perf_counter()

    @app.after_request
    def log_request(response):
        duration_ms = (time.perf_counter() - g.request_started_at) * 1000
        response.headers["X-Request-ID"] = g.request_id
        safe_path = request.url_rule.rule if request.url_rule else "<unmatched>"
        record_request(request.method, safe_path, response.status_code, duration_ms)
        if response.status_code >= 500:
            record_error("http", response.status_code, request.method, safe_path)
            if safe_path in {
                "/api/traffic/simulate",
                "/api/flood/simulate",
                "/api/energy/simulate",
            }:
                from backend.services.operations_service import record_simulation_failure
                record_simulation_failure()
        app.logger.info(
            "request_complete method=%s path=%s status=%s duration_ms=%.2f",
            request.method,
            safe_path,
            response.status_code,
            duration_ms,
            extra={"request_id": g.request_id},
        )
        return response

    @app.route("/", methods=["GET"])
    def serve_dashboard():
        """Serve the main CityTwin AI frontend dashboard."""
        return send_from_directory(app.config["FRONTEND_DIR"], "index.html")

    @app.errorhandler(404)
    def handle_not_found(err):
        """Return consistent JSON for missing routes."""
        return error_response(message="Resource not found", status_code=404)

    @app.errorhandler(405)
    def handle_method_not_allowed(err):
        """Return consistent JSON for unsupported HTTP methods."""
        return error_response(message="Method not allowed", status_code=405)

    @app.errorhandler(Exception)
    def handle_unexpected_error(err):
        """Log server-side details without exposing internals in API responses."""
        if isinstance(err, HTTPException):
            return error_response(
                message=err.description or "HTTP error",
                status_code=err.code or 500,
            )
        app.logger.exception(
            "unhandled_application_error",
            extra={"request_id": getattr(g, "request_id", None)},
        )
        return error_response(message="Internal server error", status_code=500)

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host=app.config["HOST"],
        port=app.config["PORT"],
        debug=app.config["DEBUG"],
        use_reloader=False,
    )
