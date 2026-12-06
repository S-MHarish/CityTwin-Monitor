"""Unified city data aggregation service for Phase 3."""

from typing import Any, Dict

from backend.services.city_service import get_all_zones, get_city_overview
from backend.services.data_collection_service import (
    get_collection_logs,
    get_data_sources_registry,
)
from backend.services.database_service import (
    get_db_status,
    get_demonstration_measurements,
)
from backend.services.geographic_service import get_geographic_features
from backend.services.weather_service import get_current_weather


def get_unified_data_overview() -> Dict[str, Any]:
    """Combine city zones, weather, geographic features, DB status, and sources."""
    city = get_city_overview()
    zones = get_all_zones()
    weather = get_current_weather(force_refresh=False)
    geo = get_geographic_features(force_refresh=False)
    db_status = get_db_status()
    sources = get_data_sources_registry()
    demo_measurements = get_demonstration_measurements()
    recent_logs = get_collection_logs(limit=5)

    feature_counts: Dict[str, int] = {}
    for feat in geo.get("features", []):
        ftype = feat.get("feature_type", "unknown")
        feature_counts[ftype] = feature_counts.get(ftype, 0) + 1

    obs = weather.get("observation") or {}
    return {
        "city": city,
        "zones_count": len(zones),
        "weather": {
            "status": weather["status"],
            "source": weather["source"],
            "observation": weather.get("observation"),
            "error": weather.get("error"),
        },
        "geographic_features": {
            "status": geo["status"],
            "source": geo["source"],
            "total_count": geo.get("count", 0),
            "counts_by_type": feature_counts,
            "error": geo.get("error"),
        },
        "database": db_status,
        "data_sources": sources,
        "demonstration_measurements": demo_measurements,
        "last_update_timestamps": {
            "weather_retrieved_at": obs.get("retrieved_at"),
            "last_collection_log_at": recent_logs[0]["collected_at"] if recent_logs else None,
        },
    }
