"""Dedicated operations API routes."""

from flask import Blueprint

from backend.services.operations_service import (
    get_operational_status,
    get_readiness_status,
)
from backend.utils.response import success_response


operations_bp = Blueprint("operations", __name__)


@operations_bp.route("/ready", methods=["GET"])
def readiness_check():
    data = get_readiness_status()
    return success_response(
        message="Application is ready" if data["ready"] else "Application is not ready",
        data=data,
        status_code=200 if data["ready"] else 503,
    )


@operations_bp.route("/api/operations/status", methods=["GET"])
def operations_status():
    data = get_operational_status()
    return success_response(message="Operational status retrieved", data=data)
