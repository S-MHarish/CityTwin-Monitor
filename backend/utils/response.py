"""Standardized JSON response helpers."""

from typing import Any, Optional, Tuple
from flask import Response, jsonify


def success_response(
    message: str,
    data: Optional[Any] = None,
    status_code: int = 200,
) -> Tuple[Response, int]:
    """Build a standardized success JSON response."""
    payload = {
        "success": True,
        "message": message,
        "data": data if data is not None else {},
    }
    return jsonify(payload), status_code


def error_response(
    message: str,
    status_code: int = 500,
    data: Optional[Any] = None,
) -> Tuple[Response, int]:
    """Build a standardized error JSON response."""
    payload = {
        "success": False,
        "message": message,
        "data": data if data is not None else {},
    }
    return jsonify(payload), status_code
