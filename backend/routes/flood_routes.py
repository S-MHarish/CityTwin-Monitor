"""Flood Intelligence API routes (Phase 5)."""

from flask import Blueprint, request

from backend.services.flood_analysis_service import (
    get_all_zones_flood_analysis,
    get_flood_analytics,
    get_flood_overview,
    get_single_zone_flood_analysis,
)
from backend.services.flood_hotspot_service import detect_flood_hotspots
from backend.services.flood_recommendation_service import generate_flood_recommendations
from backend.services.flood_service import get_rainfall_context, get_water_body_features
from backend.services.flood_simulation_service import simulate_flood_scenario
from backend.utils.response import error_response, success_response

flood_bp = Blueprint("flood", __name__, url_prefix="/api/flood")


@flood_bp.route("/overview", methods=["GET"])
def flood_overview():
    """Return flood intelligence summary."""
    data = get_flood_overview()
    return success_response(message="Flood intelligence overview retrieved", data=data)


@flood_bp.route("/zones", methods=["GET"])
def flood_zones():
    """Return modelled flood-risk indicators for all demonstration zones."""
    data = get_all_zones_flood_analysis()
    return success_response(message="Zone flood-risk indicators retrieved", data=data)


@flood_bp.route("/zones/<string:zone_id>", methods=["GET"])
def flood_zone_detail(zone_id: str):
    """Return detailed flood-risk analysis for one zone."""
    if not zone_id or len(zone_id) > 64:
        return error_response(message="Invalid zone ID", status_code=400)

    data = get_single_zone_flood_analysis(zone_id)
    if data is None:
        return error_response(message=f"Zone '{zone_id}' not found", status_code=404)

    return success_response(message="Zone flood analysis retrieved", data=data)


@flood_bp.route("/hotspots", methods=["GET"])
def flood_hotspots():
    """Return ranked priority areas for further flood investigation."""
    data = detect_flood_hotspots()
    return success_response(message="Flood investigation priorities retrieved", data=data)


@flood_bp.route("/rainfall", methods=["GET"])
def flood_rainfall():
    """Return available rainfall observations and source metadata."""
    data = get_rainfall_context()
    return success_response(message=f"Rainfall status: {data['status']}", data=data)


@flood_bp.route("/map", methods=["GET"])
def flood_map():
    """Return map-ready flood-risk zones, flood monitoring markers, and water-body features."""
    zones_res = get_all_zones_flood_analysis()
    water_res = get_water_body_features()
    return success_response(
        message="Flood map data retrieved",
        data={
            "data_status": zones_res["rainfall_context"].get("status"),
            "zone_assessments": zones_res["zones"],
            "flood_markers": water_res["flood_demo_markers"],
            "water_bodies": water_res["overpass_features"],
            "overpass_status": water_res["overpass_status"],
        },
    )


@flood_bp.route("/analytics", methods=["GET"])
def flood_analytics():
    """Return chart-ready rainfall and flood-risk analytics."""
    data = get_flood_analytics()
    return success_response(message="Flood analytics retrieved", data=data)


@flood_bp.route("/simulate", methods=["POST"])
def flood_simulate():
    """Run hypothetical rainfall scenario simulation."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return error_response(message="Request body must be a JSON object.", status_code=400)

    zone_id = body.get("zone_id")
    if not isinstance(zone_id, str) or not zone_id.strip():
        return error_response(message="'zone_id' is required and must be a string.", status_code=400)

    try:
        multiplier = float(body.get("rainfall_multiplier", 1.5))
        additional = float(body.get("additional_rainfall_mm", 20.0))
    except (TypeError, ValueError):
        return error_response(
            message="'rainfall_multiplier' and 'additional_rainfall_mm' must be numeric.",
            status_code=400,
        )

    try:
        result = simulate_flood_scenario(
            zone_id=zone_id.strip(),
            rainfall_multiplier=multiplier,
            additional_rainfall_mm=additional,
        )
    except LookupError as exc:
        return error_response(message=str(exc), status_code=404)
    except ValueError as exc:
        return error_response(message=str(exc), status_code=400)

    return success_response(message="Hypothetical rainfall simulation completed", data=result)


@flood_bp.route("/recommendations", methods=["GET"])
def flood_recommendations():
    """Return rule-based flood mitigation & data-gap recommendations."""
    data = generate_flood_recommendations()
    return success_response(message="Flood recommendations retrieved", data=data)
