"""Energy Intelligence API routes (Phase 6)."""

from flask import Blueprint, request

from backend.services.database_service import get_db_status
from backend.services.energy_analysis_service import (
    get_all_zones_energy,
    get_energy_analytics,
    get_energy_overview,
    get_single_zone_energy,
)
from backend.services.energy_recommendation_service import generate_energy_recommendations
from backend.services.energy_simulation_service import simulate_energy_scenario
from backend.utils.response import error_response, success_response

energy_bp = Blueprint("energy", __name__, url_prefix="/api/energy")


@energy_bp.route("/overview", methods=["GET"])
def energy_overview():
    return success_response("Energy overview retrieved", get_energy_overview())


@energy_bp.route("/zones", methods=["GET"])
def energy_zones():
    return success_response("Zone energy analysis retrieved", get_all_zones_energy())


@energy_bp.route("/zones/<string:zone_id>", methods=["GET"])
def energy_zone_detail(zone_id):
    if not zone_id or len(zone_id) > 64:
        return error_response("Invalid zone ID", 400)
    data = get_single_zone_energy(zone_id)
    if data is None:
        return error_response(f"Zone '{zone_id}' not found", 404)
    return success_response("Zone energy details retrieved", data)


@energy_bp.route("/high-demand", methods=["GET"])
def energy_high_demand():
    data = get_all_zones_energy()
    zones = [z for z in data["zones"] if z["demand_category"] in {"High", "Very High"}]
    return success_response("High-demand zones retrieved", {
        "data_status": data["data_status"],
        "is_synthetic": data["is_synthetic"],
        "high_demand_zones": zones,
    })


@energy_bp.route("/map", methods=["GET"])
def energy_map():
    data = get_all_zones_energy()
    return success_response("Energy map data retrieved", {
        "data_status": data["data_status"],
        "is_synthetic": data["is_synthetic"],
        "data_source": data["data_source"],
        "zone_summaries": data["zones"],
    })


@energy_bp.route("/analytics", methods=["GET"])
def energy_analytics():
    return success_response("Energy analytics retrieved", get_energy_analytics())


@energy_bp.route("/simulate", methods=["POST"])
def energy_simulate():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return error_response("Request body must be a JSON object.", 400)
    try:
        demand = float(body.get("demand_change_pct", 0))
        renewable = float(body.get("renewable_contribution_pct", 20))
        efficiency = float(body.get("efficiency_improvement_pct", 0))
    except (TypeError, ValueError):
        return error_response("Simulation values must be numeric.", 400)
    zone_id = body.get("zone_id")
    if zone_id is not None and (not isinstance(zone_id, str) or not zone_id.strip()):
        return error_response("'zone_id' must be a valid string when provided.", 400)
    try:
        result = simulate_energy_scenario(demand, renewable, efficiency, zone_id.strip() if zone_id else None)
    except LookupError as exc:
        return error_response(str(exc), 404)
    except ValueError as exc:
        return error_response(str(exc), 400)
    return success_response("Energy scenario simulation completed", result)


@energy_bp.route("/recommendations", methods=["GET"])
def energy_recommendations():
    return success_response("Energy recommendations retrieved", generate_energy_recommendations())


@energy_bp.route("/data-status", methods=["GET"])
def energy_data_status():
    overview = get_energy_overview()
    db_status = get_db_status()
    return success_response("Energy data and database status retrieved", {
        "energy_data": {
            "status": overview["data_status"],
            "is_synthetic": overview["is_synthetic"],
            "data_source": overview["data_source"],
        },
        "database": db_status,
        "emission_factor_status": "ASSUMPTION - configurable and not a verified regional factor",
    })
