"""Flood priority investigation hotspot identification service (Phase 5)."""

from typing import Any, Dict, Optional

from backend.services.flood_analysis_service import get_all_zones_flood_analysis


def detect_flood_hotspots(
    weather_override: Optional[Dict[str, Any]] = None,
    forecast_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Rank zones by modelled flood-risk indicator using neutral investigation language."""
    all_res = get_all_zones_flood_analysis(weather_override, forecast_override)
    zones = all_res["zones"]

    ranked = []
    for idx, z in enumerate(zones, start=1):
        score = z["risk_score"]
        label = (
            "Priority area for further investigation"
            if score is not None and score >= 50.0
            else "Routine monitoring"
            if score is not None
            else "Insufficient data"
        )
        ranked.append({
            "rank": idx,
            "zone_id": z["zone_id"],
            "zone_name": z["zone_name"],
            "latitude": z["latitude"],
            "longitude": z["longitude"],
            "risk_score": score,
            "risk_category": z["risk_category"],
            "assessment_label": label,
            "reason_for_ranking": f"Ranked #{idx} by modelled indicator ({z['risk_category']}).",
            "contributing_factors": z["contributing_factors"],
            "excluded_factors": z["excluded_factors"],
            "confidence": z["confidence"],
            "data_source": z["data_source"],
            "last_updated": z["last_updated"],
        })

    return {
        "count": len(ranked),
        "data_status": all_res["rainfall_context"].get("status"),
        "disclaimer": (
            "Rankings identify priority areas for further investigation based on modelled indicators, "
            "not confirmed flooded areas."
        ),
        "hotspots": ranked,
    }
