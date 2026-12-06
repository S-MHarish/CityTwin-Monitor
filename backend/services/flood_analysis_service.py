"""Deterministic and explainable flood-risk indicator engine (Phase 5)."""

from typing import Any, Dict, List, Optional

from backend.models import STATUS_UNAVAILABLE
from backend.services.city_service import get_all_zones, get_zone_by_id
from backend.services.flood_service import (
    ZONE_GEOGRAPHIC_CONTEXT,
    get_rainfall_context,
    get_water_body_features,
)

# Configurable prototype weights (not scientifically validated universal weights)
WEIGHT_RAINFALL = 0.50
WEIGHT_GEOGRAPHIC = 0.30
WEIGHT_TERRAIN = 0.20

RISK_THRESHOLDS = {
    "low_max": 25.0,
    "moderate_max": 50.0,
    "high_max": 75.0,
}


def classify_flood_risk(score: Optional[float]) -> str:
    """Classify a 0..100 modelled flood-risk indicator."""
    if score is None:
        return "Unavailable"
    if score < RISK_THRESHOLDS["low_max"]:
        return "Low"
    if score < RISK_THRESHOLDS["moderate_max"]:
        return "Moderate"
    if score < RISK_THRESHOLDS["high_max"]:
        return "High"
    return "Very High"


def compute_rainfall_indicator(
    current_rain_mm: Optional[float],
    forecast_accum_mm: Optional[float],
) -> Optional[float]:
    """Convert rainfall (mm) into a 0..100 prototype indicator."""
    if current_rain_mm is None:
        return None
    accum = float(forecast_accum_mm or 0.0)
    # Prototype scaling: 50mm current or 100mm 12h forecast reaches 100
    intensity_score = min(100.0, (float(current_rain_mm) / 50.0) * 100.0)
    accum_score = min(100.0, (accum / 100.0) * 100.0)
    return round(0.60 * intensity_score + 0.40 * accum_score, 2)


def evaluate_zone_flood_risk(
    zone: Dict[str, Any],
    rainfall_ctx: Dict[str, Any],
    water_body_count_in_zone: int = 0,
    terrain_score: Optional[float] = None,
) -> Dict[str, Any]:
    """Calculate transparent, modelled flood-risk indicator for one zone."""
    zid = zone["zone_id"]
    geo_meta = ZONE_GEOGRAPHIC_CONTEXT.get(zid, {
        "context_label": "General urban zone (demo context)",
        "base_geo_score": 40.0,
    })

    # Adjust geographic context slightly if live Overpass water bodies were found near zone
    geo_score = min(100.0, float(geo_meta["base_geo_score"]) + min(15.0, water_body_count_in_zone * 5.0))
    rain_indicator = compute_rainfall_indicator(
        rainfall_ctx.get("current_rainfall_mm"),
        rainfall_ctx.get("forecast_accumulated_mm"),
    )

    excluded_factors: List[str] = []
    contributing_factors: List[str] = [geo_meta["context_label"]]
    if water_body_count_in_zone > 0:
        contributing_factors.append(f"{water_body_count_in_zone} nearby water-body feature(s) (OSM)")

    if terrain_score is None:
        excluded_factors.append("terrain_elevation (no verified DEM/elevation source configured)")

    if rain_indicator is None:
        excluded_factors.append("rainfall_observations (weather source unavailable)")
        return {
            "zone_id": zid,
            "zone_name": zone["zone_name"],
            "latitude": zone["latitude"],
            "longitude": zone["longitude"],
            "rainfall_info": {
                "scope": rainfall_ctx.get("scope"),
                "current_rainfall_mm": None,
                "forecast_accumulated_mm": None,
                "status": STATUS_UNAVAILABLE,
            },
            "geographic_context": geo_meta["context_label"],
            "geographic_score": round(geo_score, 2),
            "risk_score": None,
            "risk_category": "Unavailable",
            "data_availability": STATUS_UNAVAILABLE,
            "confidence": "Insufficient data (rainfall and terrain inputs unavailable)",
            "excluded_factors": excluded_factors,
            "contributing_factors": contributing_factors,
            "last_updated": rainfall_ctx.get("retrieved_at"),
            "data_source": rainfall_ctx.get("source", "Open-Meteo API"),
            "is_synthetic": True,
        }

    # Re-normalize available weights when terrain is unavailable
    active_weights = [
        ("rainfall", WEIGHT_RAINFALL, rain_indicator),
        ("geographic", WEIGHT_GEOGRAPHIC, geo_score),
    ]
    if terrain_score is not None:
        active_weights.append(("terrain", WEIGHT_TERRAIN, float(terrain_score)))

    total_weight = sum(w for _, w, _ in active_weights)
    risk_score = round(sum((w / total_weight) * val for _, w, val in active_weights), 2)
    risk_category = classify_flood_risk(risk_score)

    contributing_factors.insert(
        0,
        f"City-level rainfall: {rainfall_ctx['current_rainfall_mm']} mm current, {rainfall_ctx['forecast_accumulated_mm']} mm forecast",
    )

    confidence = (
        "Moderate (all prototype inputs available)"
        if terrain_score is not None
        else "Reduced (terrain/elevation unavailable; weights re-normalized to 62.5% rainfall / 37.5% geographic context)"
    )

    return {
        "zone_id": zid,
        "zone_name": zone["zone_name"],
        "latitude": zone["latitude"],
        "longitude": zone["longitude"],
        "rainfall_info": {
            "scope": rainfall_ctx.get("scope"),
            "current_rainfall_mm": rainfall_ctx.get("current_rainfall_mm"),
            "forecast_accumulated_mm": rainfall_ctx.get("forecast_accumulated_mm"),
            "status": rainfall_ctx.get("status"),
        },
        "geographic_context": geo_meta["context_label"],
        "geographic_score": round(geo_score, 2),
        "risk_score": risk_score,
        "risk_category": risk_category,
        "data_availability": rainfall_ctx.get("status"),
        "confidence": confidence,
        "excluded_factors": excluded_factors,
        "contributing_factors": contributing_factors,
        "last_updated": rainfall_ctx.get("retrieved_at"),
        "data_source": f"{rainfall_ctx.get('source', 'Open-Meteo API')} + Phase 2 Demo Zones",
        "is_synthetic": True,
    }


def get_all_zones_flood_analysis(
    weather_override: Optional[Dict[str, Any]] = None,
    forecast_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Run flood-risk indicator assessment across all 8 Chennai demonstration zones."""
    zones = get_all_zones()
    rainfall_ctx = get_rainfall_context(weather_override, forecast_override)
    water_info = get_water_body_features()

    water_counts: Dict[str, int] = {}
    for feat in water_info.get("overpass_features", []):
        zid = feat.get("zone_id")
        if zid:
            water_counts[zid] = water_counts.get(zid, 0) + 1

    assessments = [
        evaluate_zone_flood_risk(z, rainfall_ctx, water_counts.get(z["zone_id"], 0), terrain_score=None)
        for z in zones
    ]
    assessments.sort(key=lambda x: x["risk_score"] if x["risk_score"] is not None else -1, reverse=True)

    return {
        "rainfall_context": rainfall_ctx,
        "overpass_water_status": water_info["overpass_status"],
        "methodology": {
            "conceptual_weights": {
                "rainfall": WEIGHT_RAINFALL,
                "geographic_context": WEIGHT_GEOGRAPHIC,
                "terrain_elevation": WEIGHT_TERRAIN,
            },
            "effective_weights_when_terrain_unavailable": {
                "rainfall": round(WEIGHT_RAINFALL / (WEIGHT_RAINFALL + WEIGHT_GEOGRAPHIC), 3),
                "geographic_context": round(WEIGHT_GEOGRAPHIC / (WEIGHT_RAINFALL + WEIGHT_GEOGRAPHIC), 3),
            },
            "thresholds": RISK_THRESHOLDS,
            "disclaimer": (
                "Prototype modelled risk indicators only. High rainfall or modelled risk does not "
                "confirm inundation or predict actual flooding."
            ),
        },
        "zones": assessments,
    }


def get_single_zone_flood_analysis(
    zone_id: str,
    weather_override: Optional[Dict[str, Any]] = None,
    forecast_override: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Return flood-risk assessment for a single zone."""
    zone = get_zone_by_id(zone_id)
    if zone is None:
        return None
    all_res = get_all_zones_flood_analysis(weather_override, forecast_override)
    match = next((z for z in all_res["zones"] if z["zone_id"] == zone["zone_id"]), None)
    return {
        "zone": match,
        "methodology": all_res["methodology"],
    }


def get_flood_overview(
    weather_override: Optional[Dict[str, Any]] = None,
    forecast_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Return Phase 5 overview KPIs."""
    all_res = get_all_zones_flood_analysis(weather_override, forecast_override)
    zones = all_res["zones"]
    rain = all_res["rainfall_context"]
    high_zones = [z for z in zones if z["risk_category"] in {"High", "Very High"}]
    rain_obs_count = len(rain.get("hourly_forecast", [])) + (1 if rain.get("current_rainfall_mm") is not None else 0)

    return {
        "available_rainfall_observations": rain_obs_count,
        "zones_analyzed": len(zones),
        "high_indicator_zones_count": len(high_zones),
        "current_data_availability": rain.get("status", STATUS_UNAVAILABLE),
        "overpass_water_status": all_res["overpass_water_status"],
        "terrain_status": STATUS_UNAVAILABLE,
        "last_updated": rain.get("retrieved_at"),
        "data_source": rain.get("source"),
    }


def get_flood_analytics(
    weather_override: Optional[Dict[str, Any]] = None,
    forecast_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Return Chart.js-ready rainfall and flood-risk analytics."""
    all_res = get_all_zones_flood_analysis(weather_override, forecast_override)
    zones = all_res["zones"]
    rain = all_res["rainfall_context"]
    hourly = rain.get("hourly_forecast", [])

    dist: Dict[str, int] = {"Low": 0, "Moderate": 0, "High": 0, "Very High": 0, "Unavailable": 0}
    for z in zones:
        cat = z["risk_category"]
        dist[cat] = dist.get(cat, 0) + 1

    return {
        "data_status": rain.get("status", STATUS_UNAVAILABLE),
        "data_source": rain.get("source"),
        "zone_labels": [z["zone_name"] for z in zones],
        "risk_score_by_zone": [z["risk_score"] for z in zones],
        "risk_category_distribution": dist,
        "rainfall_timeline": {
            "labels": [(h.get("time") or "")[11:16] for h in hourly],
            "precipitation_mm": [h.get("precipitation") for h in hourly],
            "rain_mm": [h.get("rain") for h in hourly],
            "probability_pct": [h.get("precipitation_probability") for h in hourly],
        },
        "source_availability": {
            "Open-Meteo Rainfall": rain.get("status"),
            "OSM Water Bodies": all_res["overpass_water_status"],
            "Terrain / Elevation": STATUS_UNAVAILABLE,
            "Demo Zone Context": "SYNTHETIC",
        },
    }
