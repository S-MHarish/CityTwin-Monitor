"""Reproducible hypothetical energy scenario calculations."""

from typing import Any, Dict

from backend.services.energy_analysis_service import (
    EMISSION_FACTOR_KG_PER_KWH,
    get_single_zone_energy,
)
from backend.services.energy_service import save_energy_scenario


def simulate_energy_scenario(
    demand_change_pct: float,
    renewable_contribution_pct: float,
    efficiency_improvement_pct: float,
    zone_id: str = None,
) -> Dict[str, Any]:
    if not -50.0 <= demand_change_pct <= 100.0:
        raise ValueError("demand_change_pct must be between -50 and 100.")
    if not 0.0 <= renewable_contribution_pct <= 100.0:
        raise ValueError("renewable_contribution_pct must be between 0 and 100.")
    if not 0.0 <= efficiency_improvement_pct <= 50.0:
        raise ValueError("efficiency_improvement_pct must be between 0 and 50.")

    zone_analysis = None
    if zone_id:
        zone_analysis = get_single_zone_energy(zone_id)
        if zone_analysis is None:
            raise LookupError(f"Zone '{zone_id}' not found.")
        baseline = zone_analysis["analysis"]
        if baseline["energy_consumption_kwh"] is None:
            raise ValueError(f"Insufficient baseline energy observations for zone '{zone_id}'.")
        baseline_consumption = float(baseline["energy_consumption_kwh"])
        baseline_renewable_pct = float(baseline["renewable_contribution_pct"])
        baseline_emissions = float(baseline["estimated_carbon_emissions_kg"])
        zone_name = baseline["zone_name"]
    else:
        from backend.services.energy_analysis_service import get_energy_overview
        overview = get_energy_overview()
        baseline_consumption = float(overview["total_energy_consumption_kwh"])
        baseline_renewable_pct = float(overview["renewable_energy_percentage"])
        baseline_emissions = float(overview["estimated_carbon_emissions_kg"])
        zone_name = "All CityTwin Demo Zones"

    demand_adjusted = baseline_consumption * (1.0 + demand_change_pct / 100.0)
    estimated_consumption = demand_adjusted * (1.0 - efficiency_improvement_pct / 100.0)
    estimated_renewable = estimated_consumption * renewable_contribution_pct / 100.0
    nonrenewable = max(0.0, estimated_consumption - estimated_renewable)
    estimated_emissions = nonrenewable * EMISSION_FACTOR_KG_PER_KWH
    saved = baseline_consumption - estimated_consumption
    emissions_change = estimated_emissions - baseline_emissions

    result = {
        "zone_id": zone_id,
        "zone_name": zone_name,
        "is_scenario_estimate": True,
        "is_synthetic": True,
        "assumptions": {
            "demand_change_pct": demand_change_pct,
            "renewable_contribution_pct": renewable_contribution_pct,
            "efficiency_improvement_pct": efficiency_improvement_pct,
            "emission_factor_kg_per_kwh": EMISSION_FACTOR_KG_PER_KWH,
        },
        "baseline_scenario": {
            "name": "Current baseline",
            "consumption_kwh": round(baseline_consumption, 2),
            "renewable_contribution_pct": round(baseline_renewable_pct, 2),
            "estimated_emissions_kg": round(baseline_emissions, 2),
        },
        "modified_scenario": {
            "name": "Hypothetical energy scenario",
            "estimated_consumption_kwh": round(max(0.0, estimated_consumption), 2),
            "estimated_energy_saved_kwh": round(saved, 2),
            "renewable_contribution_pct": round(renewable_contribution_pct, 2),
            "estimated_renewable_kwh": round(estimated_renewable, 2),
            "estimated_emissions_kg": round(estimated_emissions, 2),
            "change_in_estimated_emissions_kg": round(emissions_change, 2),
        },
        "disclaimer": "Hypothetical calculations based on synthetic Phase 6 data. Not a future prediction or confirmed grid outcome.",
    }
    save_energy_scenario(result)
    return result
