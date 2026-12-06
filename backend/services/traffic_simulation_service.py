"""Deterministic traffic scenario simulator (Phase 4)."""

from typing import Any, Dict

from backend.services.traffic_analysis_service import (
    classify_congestion,
    compute_congestion_score,
    get_single_zone_traffic_analysis,
)


def simulate_traffic_scenario(
    zone_id: str,
    demand_change_pct: float = 0.0,
    capacity_change_pct: float = 0.0,
) -> Dict[str, Any]:
    """Compare baseline vs. modified scenario for a selected demonstration zone."""
    if not (-80.0 <= demand_change_pct <= 200.0):
        raise ValueError("demand_change_pct must be between -80 and 200.")
    if not (-70.0 <= capacity_change_pct <= 200.0):
        raise ValueError("capacity_change_pct must be between -70 and 200.")

    zone_data = get_single_zone_traffic_analysis(zone_id)
    if zone_data is None:
        raise LookupError(f"Zone '{zone_id}' not found.")

    baseline = zone_data["analysis"]
    if baseline["total_vehicles"] is None or baseline["total_capacity"] is None:
        raise ValueError(f"Insufficient baseline traffic observations for zone '{zone_id}'.")

    base_demand = float(baseline["total_vehicles"])
    base_capacity = float(baseline["total_capacity"])
    base_util = float(baseline["road_utilization_pct"])
    base_speed = baseline["average_speed_kmh"]

    est_demand = round(base_demand * (1.0 + demand_change_pct / 100.0), 1)
    est_capacity = round(max(1.0, base_capacity * (1.0 + capacity_change_pct / 100.0)), 1)
    est_util = round((est_demand / est_capacity) * 100.0, 2)

    est_speed = None
    if base_speed is not None and base_util > 0:
        ratio = base_util / max(1.0, est_util)
        est_speed = round(min(60.0, max(5.0, float(base_speed) * ratio)), 2)

    est_score = compute_congestion_score(est_util, est_speed)
    est_category = classify_congestion(est_score)

    return {
        "zone_id": baseline["zone_id"],
        "zone_name": baseline["zone_name"],
        "is_scenario_estimate": True,
        "data_status": baseline["data_status"],
        "is_synthetic": baseline["is_synthetic"],
        "assumptions": {
            "demand_change_pct": demand_change_pct,
            "capacity_change_pct": capacity_change_pct,
        },
        "baseline_scenario": {
            "demand_vehicles": base_demand,
            "road_capacity": base_capacity,
            "road_utilization_pct": base_util,
            "average_speed_kmh": base_speed,
            "congestion_score": baseline["congestion_score"],
            "congestion_category": baseline["congestion_category"],
        },
        "modified_scenario": {
            "estimated_demand_vehicles": est_demand,
            "estimated_road_capacity": est_capacity,
            "estimated_road_utilization_pct": est_util,
            "estimated_average_speed_kmh": est_speed,
            "modelled_congestion_score": est_score,
            "congestion_category": est_category,
            "category_changed": est_category != baseline["congestion_category"],
        },
        "disclaimer": (
            "Deterministic scenario estimate based on synthetic baseline data. "
            "Does not predict actual real-world Chennai traffic conditions."
        ),
    }
