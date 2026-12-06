"""Rule-based flood mitigation recommendation engine (Phase 5)."""

from typing import Any, Dict, List, Optional

from backend.models import STATUS_UNAVAILABLE
from backend.services.flood_analysis_service import get_all_zones_flood_analysis


def generate_flood_recommendations(
    weather_override: Optional[Dict[str, Any]] = None,
    forecast_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate rule-based planning/engineering recommendations from indicators & gaps."""
    all_res = get_all_zones_flood_analysis(weather_override, forecast_override)
    zones = all_res["zones"]
    rain = all_res["rainfall_context"]
    recommendations: List[Dict[str, Any]] = []

    if rain.get("status") == STATUS_UNAVAILABLE:
        recommendations.append({
            "zone_id": "citywide",
            "zone_name": "Chennai Demo Zones",
            "priority": "High",
            "trigger": "Rainfall data unavailable",
            "recommendation": "Gather live or historical rainfall observations before relying on zone risk indicators.",
        })

    if all_res["overpass_water_status"] == STATUS_UNAVAILABLE:
        recommendations.append({
            "zone_id": "citywide",
            "zone_name": "Chennai Demo Zones",
            "priority": "Medium",
            "trigger": "Water-body / drainage geographic data unavailable",
            "recommendation": "Collect local drainage network and water-body GIS infrastructure datasets.",
        })

    recommendations.append({
        "zone_id": "citywide",
        "zone_name": "Chennai Demo Zones",
        "priority": "Medium",
        "trigger": "Terrain / elevation data unavailable",
        "recommendation": "Integrate verified Digital Elevation Model (DEM) data to restore the 20% terrain factor.",
    })

    for z in zones:
        score = z["risk_score"]
        if score is None:
            continue
        if score >= 50.0:
            recommendations.append({
                "zone_id": z["zone_id"],
                "zone_name": z["zone_name"],
                "priority": "High",
                "trigger": f"Modelled indicator {score} ({z['risk_category']})",
                "recommendation": "Prioritize engineering investigation of local stormwater drainage capacity.",
            })
        elif z["geographic_score"] >= 65.0:
            recommendations.append({
                "zone_id": z["zone_id"],
                "zone_name": z["zone_name"],
                "priority": "Medium",
                "trigger": f"Elevated geographic context ({z['geographic_score']})",
                "recommendation": "Review drainage maintenance schedules and permeable surface retention options.",
            })

    return {
        "count": len(recommendations),
        "disclaimer": (
            "Rule-based planning recommendations derived from prototype indicators and data-gap checks. "
            "Not an official flood warning or emergency instruction service."
        ),
        "recommendations": recommendations,
    }
