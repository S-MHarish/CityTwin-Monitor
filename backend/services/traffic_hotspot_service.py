"""Traffic congestion hotspot detection service (Phase 4)."""

from typing import Any, Dict, List, Optional

from backend.services.traffic_analysis_service import (
    CONGESTION_THRESHOLDS,
    get_all_zones_traffic_analysis,
)

DEFAULT_HOTSPOT_THRESHOLD = CONGESTION_THRESHOLDS["moderate_max"]  # 60.0 (High & Severe)


def detect_traffic_hotspots(
    threshold: float = DEFAULT_HOTSPOT_THRESHOLD,
    observations_override: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Identify and rank congestion hotspots above threshold."""
    if not (0.0 <= threshold <= 100.0):
        raise ValueError("Hotspot threshold must be between 0 and 100.")

    analysis = get_all_zones_traffic_analysis(observations_override=observations_override)
    hotspots = [
        z for z in analysis["zones"]
        if z["congestion_score"] is not None and z["congestion_score"] >= threshold
    ]
    hotspots.sort(key=lambda z: z["congestion_score"], reverse=True)

    ranked = []
    for idx, h in enumerate(hotspots, start=1):
        ranked.append({
            "rank": idx,
            "zone_id": h["zone_id"],
            "zone_name": h["zone_name"],
            "latitude": h["latitude"],
            "longitude": h["longitude"],
            "congestion_score": h["congestion_score"],
            "congestion_category": h["congestion_category"],
            "road_utilization_pct": h["road_utilization_pct"],
            "average_speed_kmh": h["average_speed_kmh"],
            "observation_time": h["observation_time"],
            "data_source": h["data_source"],
            "data_status": h["data_status"],
            "is_synthetic": h["is_synthetic"],
        })

    return {
        "threshold_used": threshold,
        "count": len(ranked),
        "data_status": analysis["data_status"],
        "is_synthetic": analysis["is_synthetic"],
        "disclaimer": (
            "Hotspots are ranked from synthetic demonstration observations only and do not represent live congestion."
            if analysis["is_synthetic"]
            else "Hotspots ranked from available observations."
        ),
        "hotspots": ranked,
    }
