"""Data collection, weather, geographic, and aggregation API routes (Phase 3)."""

from flask import Blueprint, request

from backend.services.city_aggregation_service import get_unified_data_overview
from backend.services.data_collection_service import (
    get_data_pipeline_status,
    get_data_sources_registry,
    trigger_data_collection,
)
from backend.services.geographic_service import get_geographic_features
from backend.services.weather_service import get_current_weather, get_weather_forecast
from backend.utils.response import error_response, success_response

data_bp = Blueprint("data", __name__, url_prefix="/api/data")


@data_bp.route("/weather/current", methods=["GET"])
def weather_current():
    """Return current available weather data for Chennai."""
    force = request.args.get("refresh", "false").lower() == "true"
    res = get_current_weather(force_refresh=force)
    return success_response(
        message=f"Weather status: {res['status']}",
        data=res,
    )


@data_bp.route("/weather/forecast", methods=["GET"])
def weather_forecast():
    """Return available hourly weather forecast for Chennai."""
    force = request.args.get("refresh", "false").lower() == "true"
    res = get_weather_forecast(force_refresh=force)
    return success_response(
        message=f"Forecast status: {res['status']}",
        data=res,
    )


@data_bp.route("/geographic/features", methods=["GET"])
def geographic_features():
    """Return geographic features with optional feature type and zone filters."""
    feature_type = request.args.get("type") or request.args.get("feature_type")
    zone_id = request.args.get("zone_id")
    force = request.args.get("refresh", "false").lower() == "true"

    res = get_geographic_features(
        feature_type=feature_type,
        zone_id=zone_id,
        force_refresh=force,
    )
    return success_response(
        message=f"Geographic features status: {res['status']}",
        data=res,
    )


@data_bp.route("/sources", methods=["GET"])
def data_sources():
    """Return available data sources and their live/cached/synthetic/unavailable statuses."""
    sources = get_data_sources_registry()
    return success_response(
        message="Data sources retrieved",
        data={"sources": sources, "count": len(sources)},
    )


@data_bp.route("/status", methods=["GET"])
def data_status():
    """Return integration status for weather, geographic data, and database."""
    status_data = get_data_pipeline_status()
    return success_response(
        message="Data pipeline status retrieved",
        data=status_data,
    )


@data_bp.route("/collect", methods=["POST"])
def data_collect():
    """Trigger a controlled data collection operation."""
    body = request.get_json(silent=True)
    if body is not None and not isinstance(body, dict):
        return error_response(message="Request body must be a JSON object.", status_code=400)

    body = body or {}
    targets = body.get("targets")
    if targets is not None and (not isinstance(targets, list) or not all(isinstance(t, str) for t in targets)):
        return error_response(message="'targets' must be a list of strings.", status_code=400)

    force = bool(body.get("force", False))

    try:
        result = trigger_data_collection(targets=targets, force=force)
    except ValueError as exc:
        return error_response(message=str(exc), status_code=400)

    return success_response(
        message="Data collection completed",
        data=result,
    )


@data_bp.route("/overview", methods=["GET"])
def data_overview():
    """Return unified city data overview."""
    overview = get_unified_data_overview()
    return success_response(
        message="Unified data overview retrieved",
        data=overview,
    )
