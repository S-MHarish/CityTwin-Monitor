"""Deterministic traffic analysis engine (Phase 4)."""

from typing import Any, Dict, List, Optional

from backend.models import STATUS_UNAVAILABLE
from backend.services.city_service import get_all_zones, get_zone_by_id
from backend.services.traffic_service import get_traffic_observations

# Configurable analysis parameters & documented assumptions
FREE_FLOW_SPEED_KMH = 50.0
CONGESTION_WEIGHT_UTILIZATION = 0.65
CONGESTION_WEIGHT_SPEED_DROP = 0.35

CONGESTION_THRESHOLDS = {
    "low_max": 35.0,
    "moderate_max": 60.0,
    "high_max": 80.0,
}


def classify_congestion(score: Optional[float]) -> str:
    """Categorize a 0..100 congestion score into 4 standardized tiers."""
    if score is None:
        return "Unavailable"
    if score < CONGESTION_THRESHOLDS["low_max"]:
        return "Low congestion"
    if score < CONGESTION_THRESHOLDS["moderate_max"]:
        return "Moderate congestion"
    if score < CONGESTION_THRESHOLDS["high_max"]:
        return "High congestion"
    return "Severe congestion"


def compute_congestion_score(
    utilization_pct: Optional[float],
    avg_speed: Optional[float],
) -> Optional[float]:
    """Compute deterministic congestion score (0..100).

    When average_speed is available:
      score = 0.65 * min(100, utilization_pct) + 0.35 * speed_drop_pct
    When average_speed is missing:
      score = min(100, utilization_pct) without inventing a speed value.
    """
    if utilization_pct is None:
        return None

    util_component = min(100.0, max(0.0, utilization_pct))
    if avg_speed is None:
        return round(util_component, 2)

    speed_drop = max(0.0, min(100.0, ((FREE_FLOW_SPEED_KMH - avg_speed) / FREE_FLOW_SPEED_KMH) * 100.0))
    score = (CONGESTION_WEIGHT_UTILIZATION * util_component) + (CONGESTION_WEIGHT_SPEED_DROP * speed_drop)
    return round(min(100.0, max(0.0, score)), 2)


def analyze_zone_traffic(
    zone: Dict[str, Any],
    observations: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """Compute deterministic traffic metrics for a single zone."""
    zone_obs = [o for o in observations if o.get("zone_id") == zone["zone_id"]]
    if not zone_obs:
        return {
            "zone_id": zone["zone_id"],
            "zone_name": zone["zone_name"],
            "latitude": zone["latitude"],
            "longitude": zone["longitude"],
            "observation_count": 0,
            "total_vehicles": None,
            "total_capacity": None,
            "traffic_density_veh_per_km2": None,
            "road_utilization_pct": None,
            "average_speed_kmh": None,
            "congestion_score": None,
            "congestion_category": "Unavailable",
            "observation_time": None,
            "data_source": "None",
            "data_status": STATUS_UNAVAILABLE,
            "is_synthetic": False,
        }

    total_vehicles = sum(int(o["vehicle_count"]) for o in zone_obs)
    total_capacity = sum(int(o["road_capacity"]) for o in zone_obs)
    total_area = sum(float(o["observation_area_km2"]) for o in zone_obs)

    valid_speeds = [float(o["average_speed"]) for o in zone_obs if o.get("average_speed") is not None]
    avg_speed = round(sum(valid_speeds) / len(valid_speeds), 2) if valid_speeds else None

    density = round(total_vehicles / total_area, 2) if total_area > 0 else None
    utilization = round((total_vehicles / total_capacity) * 100.0, 2) if total_capacity > 0 else None
    score = compute_congestion_score(utilization, avg_speed)
    category = classify_congestion(score)

    return {
        "zone_id": zone["zone_id"],
        "zone_name": zone["zone_name"],
        "latitude": zone["latitude"],
        "longitude": zone["longitude"],
        "observation_count": len(zone_obs),
        "total_vehicles": total_vehicles,
        "total_capacity": total_capacity,
        "traffic_density_veh_per_km2": density,
        "road_utilization_pct": utilization,
        "average_speed_kmh": avg_speed,
        "congestion_score": score,
        "congestion_category": category,
        "observation_time": max(o["observation_time"] for o in zone_obs),
        "data_source": zone_obs[0]["data_source"],
        "data_status": zone_obs[0]["data_status"],
        "is_synthetic": any(bool(o.get("is_synthetic")) for o in zone_obs),
    }


def get_all_zones_traffic_analysis(
    observations_override: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Analyze traffic across all Chennai demonstration zones."""
    zones = get_all_zones()
    obs_res = get_traffic_observations(observations_override=observations_override)
    observations = obs_res["observations"]

    zone_analyses = [analyze_zone_traffic(z, observations) for z in zones]
    zone_analyses.sort(key=lambda x: x["congestion_score"] if x["congestion_score"] is not None else -1, reverse=True)

    return {
        "data_status": obs_res["status"],
        "is_synthetic": obs_res["is_synthetic"],
        "data_source": obs_res["data_source"],
        "methodology": {
            "free_flow_speed_kmh": FREE_FLOW_SPEED_KMH,
            "weights": {
                "road_utilization": CONGESTION_WEIGHT_UTILIZATION,
                "speed_drop": CONGESTION_WEIGHT_SPEED_DROP,
            },
            "thresholds": CONGESTION_THRESHOLDS,
            "note": "Modelled indicators based on available observations; synthetic demo data is not real Chennai traffic.",
        },
        "zones": zone_analyses,
    }


def get_single_zone_traffic_analysis(
    zone_id: str,
    observations_override: Optional[List[Dict[str, Any]]] = None,
) -> Optional[Dict[str, Any]]:
    """Return detailed traffic analysis and raw observations for one zone."""
    zone = get_zone_by_id(zone_id)
    if zone is None:
        return None

    obs_res = get_traffic_observations(zone_id=zone_id, observations_override=observations_override)
    analysis = analyze_zone_traffic(zone, obs_res["observations"])
    return {
        "analysis": analysis,
        "observations": obs_res["observations"],
    }


def get_traffic_overview(
    observations_override: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Compute overview KPIs across all monitored demonstration zones."""
    all_data = get_all_zones_traffic_analysis(observations_override=observations_override)
    zones = all_data["zones"]
    valid_scores = [z["congestion_score"] for z in zones if z["congestion_score"] is not None]
    high_or_severe = [
        z for z in zones
        if z["congestion_category"] in {"High congestion", "Severe congestion"}
    ]
    total_obs = sum(z["observation_count"] for z in zones)

    return {
        "total_monitored_zones": len(zones),
        "high_congestion_zones_count": len(high_or_severe),
        "average_congestion_score": round(sum(valid_scores) / len(valid_scores), 2) if valid_scores else None,
        "available_observations_count": total_obs,
        "data_status": all_data["data_status"],
        "is_synthetic": all_data["is_synthetic"],
        "data_source": all_data["data_source"],
    }


def get_traffic_analytics(
    observations_override: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Return Chart.js-ready analytics arrays."""
    all_data = get_all_zones_traffic_analysis(observations_override=observations_override)
    zones = all_data["zones"]

    category_counts: Dict[str, int] = {
        "Low congestion": 0,
        "Moderate congestion": 0,
        "High congestion": 0,
        "Severe congestion": 0,
        "Unavailable": 0,
    }
    for z in zones:
        cat = z["congestion_category"]
        category_counts[cat] = category_counts.get(cat, 0) + 1

    return {
        "data_status": all_data["data_status"],
        "is_synthetic": all_data["is_synthetic"],
        "data_source": all_data["data_source"],
        "labels": [z["zone_name"] for z in zones],
        "congestion_by_zone": [z["congestion_score"] for z in zones],
        "vehicle_count_by_zone": [z["total_vehicles"] for z in zones],
        "average_speed_by_zone": [z["average_speed_kmh"] for z in zones],
        "category_distribution": category_counts,
    }
