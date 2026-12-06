"""Controlled data collection orchestrator and source registry."""

from datetime import datetime, timezone
import time
from typing import Any, Dict, List, Optional

from backend.models import (
    STATUS_CACHED,
    STATUS_LIVE,
    STATUS_SYNTHETIC,
    STATUS_UNAVAILABLE,
)
from backend.services.database_service import (
    get_collection_logs,
    get_db_status,
    log_collection_run,
)
from backend.services.geographic_service import get_geographic_features
from backend.services.weather_service import get_current_weather
from config import Config

_last_collect_epoch: float = 0.0
MIN_COLLECT_COOLDOWN_SECONDS = 15


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_data_sources_registry() -> List[Dict[str, Any]]:
    """Return all configured data sources and their current statuses."""
    weather_res = get_current_weather(force_refresh=False)
    geo_res = get_geographic_features(force_refresh=False)
    db_res = get_db_status()

    weather_obs = weather_res.get("observation") or {}
    geo_features = geo_res.get("features") or []
    geo_last_updated = geo_features[0].get("retrieved_at") if geo_features else None

    return [
        {
            "source_name": "Open-Meteo API",
            "source_type": "external_weather_api",
            "source_url": Config.OPEN_METEO_BASE_URL,
            "data_status": weather_res["status"],
            "last_updated": weather_obs.get("retrieved_at"),
            "description": "Live & hourly weather/rainfall telemetry for Chennai (13.0827, 80.2707).",
            "error": weather_res.get("error"),
        },
        {
            "source_name": "OpenStreetMap / Overpass API",
            "source_type": "external_geospatial_api",
            "source_url": Config.OVERPASS_API_URL,
            "data_status": geo_res["status"],
            "last_updated": geo_last_updated,
            "description": "Urban geographic features (roads, water bodies, parks, buildings) with OSM attribution.",
            "error": geo_res.get("error"),
        },
        {
            "source_name": "Supabase PostgreSQL",
            "source_type": "database",
            "source_url": Config.SUPABASE_URL or None,
            "data_status": db_res["status"],
            "last_updated": _utc_now(),
            "description": db_res["message"],
            "error": None if db_res["connected"] else db_res["message"],
        },
        {
            "source_name": "Phase 2 Demonstration Datasets",
            "source_type": "synthetic_demo_data",
            "source_url": None,
            "data_status": STATUS_SYNTHETIC,
            "last_updated": None,
            "description": "Approximate Chennai zones, demo markers, and placeholder domain metrics.",
            "error": None,
        },
    ]


def get_data_pipeline_status() -> Dict[str, Any]:
    """Return status summary of weather, geographic, database, and last collection."""
    weather_res = get_current_weather(force_refresh=False)
    geo_res = get_geographic_features(force_refresh=False)
    db_res = get_db_status()
    logs = get_collection_logs(limit=1)

    return {
        "weather_integration_status": weather_res["status"],
        "geographic_integration_status": geo_res["status"],
        "database_connection_status": db_res["status"],
        "database_mode": db_res["mode"],
        "last_collection_time": logs[0]["collected_at"] if logs else None,
        "available_data_categories": [
            "weather_observations",
            "weather_forecast",
            "geographic_features",
            "city_zones",
            "demonstration_measurements",
        ],
    }


def trigger_data_collection(
    targets: Optional[List[str]] = None,
    force: bool = False,
) -> Dict[str, Any]:
    """Run a controlled data collection pass while preventing excessive API calls."""
    global _last_collect_epoch
    allowed_targets = {"weather", "geographic"}
    selected = targets if targets else ["weather", "geographic"]

    invalid = [t for t in selected if t not in allowed_targets]
    if invalid:
        raise ValueError(f"Invalid collection target(s): {', '.join(invalid)}. Allowed: weather, geographic.")

    now_epoch = time.time()
    within_cooldown = (now_epoch - _last_collect_epoch) < MIN_COLLECT_COOLDOWN_SECONDS
    effective_force = bool(force and not within_cooldown)

    results: Dict[str, Any] = {}
    logs_created: List[Dict[str, Any]] = []

    if "weather" in selected:
        w_res = get_current_weather(force_refresh=effective_force)
        count = 1 if w_res.get("observation") else 0
        log_entry = log_collection_run(
            source_name="Open-Meteo API",
            status=w_res["status"],
            records_collected=count,
            error_message=w_res.get("error"),
        )
        logs_created.append(log_entry)
        results["weather"] = {
            "status": w_res["status"],
            "records_collected": count,
            "error": w_res.get("error"),
        }

    if "geographic" in selected:
        g_res = get_geographic_features(force_refresh=effective_force)
        count = g_res.get("count", 0)
        log_entry = log_collection_run(
            source_name="OpenStreetMap / Overpass API",
            status=g_res["status"],
            records_collected=count,
            error_message=g_res.get("error"),
        )
        logs_created.append(log_entry)
        results["geographic"] = {
            "status": g_res["status"],
            "records_collected": count,
            "error": g_res.get("error"),
        }

    if effective_force:
        _last_collect_epoch = now_epoch

    return {
        "cooldown_active": within_cooldown and force,
        "results": results,
        "logs_recorded": logs_created,
    }
