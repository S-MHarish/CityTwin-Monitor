"""Flood rainfall and geographic context data service (Phase 5)."""

from typing import Any, Dict, List, Optional

from backend.models import STATUS_UNAVAILABLE
from backend.services.city_service import get_all_zones, get_markers
from backend.services.geographic_service import get_geographic_features
from backend.services.weather_service import get_current_weather, get_weather_forecast

# Approximate demonstration geographic context scores (0..100) based on zone descriptions
# in city_zones.json. These are prototype assumptions, not hydraulic measurements.
ZONE_GEOGRAPHIC_CONTEXT: Dict[str, Dict[str, Any]] = {
    "velachery": {
        "context_label": "Low-lying marshland drainage basin (demo context)",
        "base_geo_score": 78.0,
    },
    "perungudi": {
        "context_label": "Wetland & Pallikaranai marshland edge (demo context)",
        "base_geo_score": 72.0,
    },
    "adyar": {
        "context_label": "Coastal & Adyar River estuary corridor (demo context)",
        "base_geo_score": 68.0,
    },
    "mylapore": {
        "context_label": "Coastal corridor near Buckingham Canal (demo context)",
        "base_geo_score": 62.0,
    },
    "t-nagar": {
        "context_label": "High-density impervious commercial core (demo context)",
        "base_geo_score": 54.0,
    },
    "guindy": {
        "context_label": "Industrial & arterial transit corridor (demo context)",
        "base_geo_score": 48.0,
    },
    "tambaram": {
        "context_label": "Southern suburban rail & highway corridor (demo context)",
        "base_geo_score": 42.0,
    },
    "anna-nagar": {
        "context_label": "Planned grid-layout urban neighborhood (demo context)",
        "base_geo_score": 35.0,
    },
}


def get_rainfall_context(
    weather_override: Optional[Dict[str, Any]] = None,
    forecast_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Retrieve city-level rainfall observations and hourly forecast from Phase 3."""
    weather_res = weather_override if weather_override is not None else get_current_weather(force_refresh=False)
    forecast_res = forecast_override if forecast_override is not None else get_weather_forecast(force_refresh=False)

    obs = weather_res.get("observation")
    forecast = forecast_res.get("forecast") or {}
    hourly = forecast.get("hourly_forecast") or []

    if obs is None:
        return {
            "status": STATUS_UNAVAILABLE,
            "source": weather_res.get("source", "Open-Meteo API"),
            "scope": "city_level_context",
            "current_rainfall_mm": None,
            "current_precipitation_mm": None,
            "forecast_accumulated_mm": None,
            "forecast_peak_prob_pct": None,
            "observation_time": None,
            "retrieved_at": None,
            "hourly_forecast": [],
            "error": weather_res.get("error") or "Rainfall data unavailable.",
        }

    rain_val = obs.get("rainfall")
    precip_val = obs.get("precipitation")
    effective_current = float(rain_val if rain_val is not None else (precip_val or 0.0))

    accumulated = round(
        sum(float(h.get("precipitation") or 0.0) for h in hourly),
        2,
    ) if hourly else 0.0
    peak_prob = max(
        (int(h.get("precipitation_probability") or 0) for h in hourly),
        default=0,
    )

    return {
        "status": weather_res.get("status", STATUS_UNAVAILABLE),
        "source": obs.get("source", "Open-Meteo API"),
        "scope": "city_level_context (not zone-specific rain gauge)",
        "current_rainfall_mm": effective_current,
        "current_precipitation_mm": float(precip_val or 0.0),
        "forecast_accumulated_mm": accumulated,
        "forecast_peak_prob_pct": peak_prob,
        "observation_time": obs.get("observation_time"),
        "retrieved_at": obs.get("retrieved_at"),
        "hourly_forecast": hourly,
        "error": weather_res.get("error"),
    }


def get_water_body_features() -> Dict[str, Any]:
    """Retrieve available water-body features from Overpass and flood demo markers."""
    geo_res = get_geographic_features(feature_type="water_body", force_refresh=False)
    flood_markers = get_markers(category="flood")
    return {
        "overpass_status": geo_res.get("status", STATUS_UNAVAILABLE),
        "overpass_features": geo_res.get("features", []),
        "overpass_error": geo_res.get("error"),
        "flood_demo_markers": flood_markers,
        "zones": get_all_zones(),
    }
