"""Rule-based traffic recommendation engine (Phase 4)."""

from typing import Any, Dict, List, Optional

from backend.services.traffic_analysis_service import get_all_zones_traffic_analysis


def generate_traffic_recommendations(
    observations_override: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Generate deterministic rule-based recommendations from calculated metrics."""
    analysis = get_all_zones_traffic_analysis(observations_override=observations_override)
    zones = analysis["zones"]
    recommendations: List[Dict[str, Any]] = []

    valid_zones = [z for z in zones if z["congestion_score"] is not None]
    total_vehicles_all = sum(z["total_vehicles"] for z in valid_zones if z["total_vehicles"] is not None)

    for z in zones:
        score = z["congestion_score"]
        util = z["road_utilization_pct"]
        z_vehicles = z["total_vehicles"]

        if score is None:
            recommendations.append({
                "zone_id": z["zone_id"],
                "zone_name": z["zone_name"],
                "priority": "Info",
                "trigger_metric": "Missing observations",
                "recommendation": "Collect validated traffic observations before evaluating corridor interventions.",
            })
            continue

        if score >= 80.0:
            recommendations.append({
                "zone_id": z["zone_id"],
                "zone_name": z["zone_name"],
                "priority": "High",
                "trigger_metric": f"Congestion score {score} (Severe)",
                "recommendation": "Review traffic signal coordination, peak-hour junction control, and public transit prioritization.",
            })
        elif score >= 60.0:
            recommendations.append({
                "zone_id": z["zone_id"],
                "zone_name": z["zone_name"],
                "priority": "Medium",
                "trigger_metric": f"Congestion score {score} (High)",
                "recommendation": "Review signal timing offsets and evaluate peak-period corridor balancing.",
            })

        if util is not None and util >= 85.0:
            recommendations.append({
                "zone_id": z["zone_id"],
                "zone_name": z["zone_name"],
                "priority": "High",
                "trigger_metric": f"Road utilization {util}%",
                "recommendation": "Evaluate alternative parallel routes and traffic demand distribution measures.",
            })

        if total_vehicles_all > 0 and z_vehicles is not None and (z_vehicles / total_vehicles_all) >= 0.22:
            share_pct = round((z_vehicles / total_vehicles_all) * 100.0, 1)
            recommendations.append({
                "zone_id": z["zone_id"],
                "zone_name": z["zone_name"],
                "priority": "Medium",
                "trigger_metric": f"Demand concentration ({share_pct}% of observed total)",
                "recommendation": "Study nearby arterial route alternatives to reduce single-zone demand concentration.",
            })

    if not recommendations:
        recommendations.append({
            "zone_id": "citywide",
            "zone_name": "Chennai Demo Zones",
            "priority": "Low",
            "trigger_metric": "Baseline within normal thresholds",
            "recommendation": "Maintain routine traffic monitoring and expand field sensor coverage in future phases.",
        })

    return {
        "count": len(recommendations),
        "data_status": analysis["data_status"],
        "is_synthetic": analysis["is_synthetic"],
        "disclaimer": (
            "Rule-based recommendations derived from synthetic demonstration metrics."
            if analysis["is_synthetic"]
            else "Rule-based recommendations derived from available observations."
        ),
        "recommendations": recommendations,
    }
