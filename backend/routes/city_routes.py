"""City geospatial API routes for CityTwin AI (Phase 2)."""

from flask import Blueprint, request

from backend.services.city_service import (
    get_all_zones,
    get_city_metadata,
    get_city_overview,
    get_markers,
    get_zone_by_id,
)
from backend.utils.response import error_response, success_response

city_bp = Blueprint("city", __name__, url_prefix="/api/city")


@city_bp.route("/overview", methods=["GET"])
def city_overview():
    """Return demo city overview and default map viewport configuration."""
    data = get_city_overview()
    return success_response(message="City overview retrieved", data=data)


@city_bp.route("/zones", methods=["GET"])
def city_zones():
    """Return all demonstration city zones."""
    zones = get_all_zones()
    return success_response(
        message="Demonstration city zones retrieved",
        data={"zones": zones, "count": len(zones)},
    )


@city_bp.route("/zones/<string:zone_id>", methods=["GET"])
def city_zone_detail(zone_id: str):
    """Return details for a specific demonstration zone."""
    if not zone_id or len(zone_id) > 64:
        return error_response(message="Invalid zone ID", status_code=400)

    zone = get_zone_by_id(zone_id)
    if zone is None:
        return error_response(
            message=f"Zone '{zone_id}' not found",
            status_code=404,
        )
    return success_response(message="Zone details retrieved", data=zone)


@city_bp.route("/markers", methods=["GET"])
def city_markers():
    """Return demonstration map markers, with optional category filtering."""
    category = request.args.get("category")
    try:
        markers = get_markers(category=category)
    except ValueError as exc:
        return error_response(message=str(exc), status_code=400)

    return success_response(
        message="Demonstration map markers retrieved",
        data={
            "markers": markers,
            "count": len(markers),
            "category_filter": category.strip().lower() if category else "all",
        },
    )


@city_bp.route("/metadata", methods=["GET"])
def city_metadata():
    """Return map provider and demonstration data transparency metadata."""
    data = get_city_metadata()
    return success_response(message="City map metadata retrieved", data=data)
