"""Traffic Intelligence API routes (Phase 4)."""

from flask import Blueprint, request

from backend.services.traffic_analysis_service import (
    get_all_zones_traffic_analysis,
    get_single_zone_traffic_analysis,
    get_traffic_analytics,
    get_traffic_overview,
)
from backend.services.traffic_hotspot_service import (
    DEFAULT_HOTSPOT_THRESHOLD,
    detect_traffic_hotspots,
)
from backend.services.traffic_recommendation_service import generate_traffic_recommendations
from backend.services.traffic_service import get_traffic_observations
from backend.services.traffic_simulation_service import simulate_traffic_scenario
from backend.utils.response import error_response, success_response

traffic_bp = Blueprint("traffic", __name__, url_prefix="/api/traffic")


@traffic_bp.route("/overview", methods=["GET"])
def traffic_overview():
    """Return traffic summary metrics across monitored demonstration zones."""
    data = get_traffic_overview()
    return success_response(message="Traffic overview retrieved", data=data)


@traffic_bp.route("/zones", methods=["GET"])
def traffic_zones():
    """Return traffic analysis by zone."""
    data = get_all_zones_traffic_analysis()
    return success_response(message="Zone traffic analysis retrieved", data=data)


@traffic_bp.route("/zones/<string:zone_id>", methods=["GET"])
def traffic_zone_detail(zone_id: str):
    """Return detailed traffic analysis and observations for a single zone."""
    if not zone_id or len(zone_id) > 64:
        return error_response(message="Invalid zone ID", status_code=400)

    data = get_single_zone_traffic_analysis(zone_id)
    if data is None:
        return error_response(message=f"Zone '{zone_id}' not found", status_code=404)

    return success_response(message="Zone traffic details retrieved", data=data)


@traffic_bp.route("/hotspots", methods=["GET"])
def traffic_hotspots():
    """Return ranked congestion hotspots."""
    raw_threshold = request.args.get("threshold")
    threshold = DEFAULT_HOTSPOT_THRESHOLD
    if raw_threshold is not None:
        try:
            threshold = float(raw_threshold)
        except ValueError:
            return error_response(message="Query parameter 'threshold' must be numeric.", status_code=400)

    try:
        data = detect_traffic_hotspots(threshold=threshold)
    except ValueError as exc:
        return error_response(message=str(exc), status_code=400)

    return success_response(message="Traffic hotspots retrieved", data=data)


@traffic_bp.route("/map", methods=["GET"])
def traffic_map():
    """Return traffic observation markers, zone congestion summaries, and hotspots for Leaflet."""
    obs_res = get_traffic_observations()
    zones_analysis = get_all_zones_traffic_analysis()
    hotspots_res = detect_traffic_hotspots()

    return success_response(
        message="Traffic map data retrieved",
        data={
            "data_status": obs_res["status"],
            "is_synthetic": obs_res["is_synthetic"],
            "data_source": obs_res["data_source"],
            "observations": obs_res["observations"],
            "zone_summaries": zones_analysis["zones"],
            "hotspots": hotspots_res["hotspots"],
        },
    )


@traffic_bp.route("/analytics", methods=["GET"])
def traffic_analytics():
    """Return chart-ready traffic analytics."""
    data = get_traffic_analytics()
    return success_response(message="Traffic analytics retrieved", data=data)


@traffic_bp.route("/simulate", methods=["POST"])
def traffic_simulate():
    """Run deterministic traffic scenario simulation."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return error_response(message="Request body must be a JSON object.", status_code=400)

    zone_id = body.get("zone_id")
    if not isinstance(zone_id, str) or not zone_id.strip():
        return error_response(message="'zone_id' is required and must be a string.", status_code=400)

    try:
        demand_change_pct = float(body.get("demand_change_pct", 0.0))
        capacity_change_pct = float(body.get("capacity_change_pct", 0.0))
    except (TypeError, ValueError):
        return error_response(
            message="'demand_change_pct' and 'capacity_change_pct' must be numeric.",
            status_code=400,
        )

    try:
        result = simulate_traffic_scenario(
            zone_id=zone_id.strip(),
            demand_change_pct=demand_change_pct,
            capacity_change_pct=capacity_change_pct,
        )
    except LookupError as exc:
        return error_response(message=str(exc), status_code=404)
    except ValueError as exc:
        return error_response(message=str(exc), status_code=400)

    return success_response(message="Traffic scenario simulation completed", data=result)


@traffic_bp.route("/recommendations", methods=["GET"])
def traffic_recommendations():
    """Return rule-based traffic improvement recommendations."""
    data = generate_traffic_recommendations()
    return success_response(message="Traffic recommendations retrieved", data=data)
