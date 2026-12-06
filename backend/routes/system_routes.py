"""System health, readiness, info, and operations API routes."""

from flask import Blueprint

from backend.services.health_service import get_health_status
from backend.services.system_service import (
    get_system_info,
    get_system_status,
)
from backend.utils.response import success_response

system_bp = Blueprint("system", __name__)


@system_bp.route("/health", methods=["GET"])
def health_check():
    """Return application health status."""
    data = get_health_status()
    return success_response(message="Application is healthy", data=data)


@system_bp.route("/api/system/info", methods=["GET"])
def system_info():
    """Return project metadata, environment, and available modules."""
    data = get_system_info()
    return success_response(message="System information retrieved", data=data)


@system_bp.route("/api/system/status", methods=["GET"])
def system_status():
    """Return backend operational status and timestamp."""
    data = get_system_status()
    return success_response(message="System is running", data=data)
