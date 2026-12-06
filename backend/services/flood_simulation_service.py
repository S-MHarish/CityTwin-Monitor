"""Deterministic hypothetical rainfall scenario simulator (Phase 5)."""

from typing import Any, Dict

from backend.services.city_service import get_zone_by_id
from backend.services.flood_analysis_service import (
    evaluate_zone_flood_risk,
    get_rainfall_context,
)


def simulate_flood_scenario(
    zone_id: str,
    rainfall_multiplier: float = 1.5,
    additional_rainfall_mm: float = 20.0,
) -> Dict[str, Any]:
    """Evaluate Baseline, Increased Rainfall, and Heavy Rainfall hypothetical scenarios."""
    if not (0.5 <= rainfall_multiplier <= 5.0):
        raise ValueError("rainfall_multiplier must be between 0.5 and 5.0.")
    if not (0.0 <= additional_rainfall_mm <= 250.0):
        raise ValueError("additional_rainfall_mm must be between 0 and 250 mm.")

    zone = get_zone_by_id(zone_id)
    if zone is None:
        raise LookupError(f"Zone '{zone_id}' not found.")

    base_rain = get_rainfall_context()
    base_current = float(base_rain.get("current_rainfall_mm") or 0.0)
    base_accum = float(base_rain.get("forecast_accumulated_mm") or 0.0)

    baseline_eval = evaluate_zone_flood_risk(zone, base_rain)
    base_score = baseline_eval["risk_score"] if baseline_eval["risk_score"] is not None else 0.0

    # Scenario 2: User-defined increased rainfall
    inc_current = round(base_current * rainfall_multiplier + additional_rainfall_mm, 2)
    inc_accum = round(base_accum * rainfall_multiplier + additional_rainfall_mm, 2)
    inc_ctx = {
        **base_rain,
        "status": "SYNTHETIC",
        "current_rainfall_mm": inc_current,
        "forecast_accumulated_mm": inc_accum,
    }
    inc_eval = evaluate_zone_flood_risk(zone, inc_ctx)

    # Scenario 3: Heavy rainfall assumption
    heavy_mult = max(rainfall_multiplier, 2.5)
    heavy_add = max(additional_rainfall_mm, 45.0)
    heavy_current = round(base_current * heavy_mult + heavy_add, 2)
    heavy_accum = round(base_accum * heavy_mult + heavy_add, 2)
    heavy_ctx = {
        **base_rain,
        "status": "SYNTHETIC",
        "current_rainfall_mm": heavy_current,
        "forecast_accumulated_mm": heavy_accum,
    }
    heavy_eval = evaluate_zone_flood_risk(zone, heavy_ctx)

    def _format_scenario(name: str, rain_input: float, eval_res: Dict[str, Any]) -> Dict[str, Any]:
        score = eval_res["risk_score"]
        diff = round(score - base_score, 2) if (score is not None and baseline_eval["risk_score"] is not None) else None
        return {
            "scenario_name": name,
            "scenario_rainfall_mm": rain_input,
            "modelled_risk_score": score,
            "risk_category": eval_res["risk_category"],
            "difference_from_baseline": diff,
            "contributing_factors": eval_res["contributing_factors"],
        }

    return {
        "zone_id": zone["zone_id"],
        "zone_name": zone["zone_name"],
        "is_hypothetical": True,
        "assumptions": {
            "rainfall_multiplier": rainfall_multiplier,
            "additional_rainfall_mm": additional_rainfall_mm,
        },
        "scenarios": [
            _format_scenario("Baseline", base_current, baseline_eval),
            _format_scenario("Increased rainfall", inc_current, inc_eval),
            _format_scenario("Heavy rainfall assumption", heavy_current, heavy_eval),
        ],
        "disclaimer": (
            "Hypothetical model output only. Does not predict actual inundation or real flooding."
        ),
    }
