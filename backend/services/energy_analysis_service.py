"""Deterministic zone and city-level energy analysis."""

from typing import Any, Dict, List, Optional

from backend.models import STATUS_UNAVAILABLE
from backend.services.city_service import get_all_zones, get_zone_by_id
from backend.services.energy_service import get_energy_observations

# Configurable assumptions
EMISSION_FACTOR_KG_PER_KWH = 0.86
DEMAND_THRESHOLDS_KWH = {
    "low_max": 15000.0,
    "moderate_max": 22000.0,
    "high_max": 28000.0,
}


def classify_energy_demand(consumption_kwh: Optional[float]) -> str:
    if consumption_kwh is None:
        return "Unavailable"
    if consumption_kwh < DEMAND_THRESHOLDS_KWH["low_max"]:
        return "Low"
    if consumption_kwh < DEMAND_THRESHOLDS_KWH["moderate_max"]:
        return "Moderate"
    if consumption_kwh < DEMAND_THRESHOLDS_KWH["high_max"]:
        return "High"
    return "Very High"


def analyze_zone(zone: Dict[str, Any], observations: List[Dict[str, Any]]) -> Dict[str, Any]:
    zone_obs = [o for o in observations if o["zone_id"] == zone["zone_id"]]
    if not zone_obs:
        return {
            "zone_id": zone["zone_id"],
            "zone_name": zone["zone_name"],
            "latitude": zone["latitude"],
            "longitude": zone["longitude"],
            "energy_consumption_kwh": None,
            "peak_demand_kw": None,
            "renewable_energy_kwh": None,
            "renewable_contribution_pct": None,
            "estimated_carbon_emissions_kg": None,
            "energy_efficiency_indicator": None,
            "demand_category": "Unavailable",
            "observation_time": None,
            "data_source": "None",
            "data_status": STATUS_UNAVAILABLE,
            "is_synthetic": False,
        }

    consumption = round(sum(float(o["energy_consumption_kwh"]) for o in zone_obs), 2)
    peak = round(max(float(o["peak_demand_kw"]) for o in zone_obs), 2)
    renewable = round(sum(float(o["renewable_energy_kwh"]) for o in zone_obs), 2)
    renewable_pct = round((renewable / consumption * 100.0) if consumption else 0.0, 2)
    nonrenewable = max(0.0, consumption - renewable)
    emissions = round(nonrenewable * EMISSION_FACTOR_KG_PER_KWH, 2)
    efficiency = round((1.0 - (peak / (consumption if consumption else 1.0))) * 100.0, 2)
    efficiency = round(max(0.0, min(100.0, efficiency)), 2)

    return {
        "zone_id": zone["zone_id"],
        "zone_name": zone["zone_name"],
        "latitude": zone["latitude"],
        "longitude": zone["longitude"],
        "energy_consumption_kwh": consumption,
        "peak_demand_kw": peak,
        "renewable_energy_kwh": renewable,
        "renewable_contribution_pct": renewable_pct,
        "estimated_carbon_emissions_kg": emissions,
        "energy_efficiency_indicator": efficiency,
        "demand_category": classify_energy_demand(consumption),
        "observation_time": max(o["observation_time"] for o in zone_obs),
        "data_source": zone_obs[0]["data_source"],
        "data_status": zone_obs[0]["data_status"],
        "is_synthetic": any(bool(o["is_synthetic"]) for o in zone_obs),
    }


def get_all_zones_energy(observations_override: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    zones = get_all_zones()
    result = get_energy_observations(observations_override=observations_override)
    analyzed = [analyze_zone(z, result["observations"]) for z in zones]
    analyzed.sort(key=lambda z: z["energy_consumption_kwh"] or -1, reverse=True)
    return {
        "data_status": result["status"],
        "is_synthetic": result["is_synthetic"],
        "data_source": result["data_source"],
        "methodology": {
            "emission_factor_kg_per_kwh": EMISSION_FACTOR_KG_PER_KWH,
            "emission_factor_status": "ASSUMPTION - not a verified regional electricity-grid factor",
            "demand_thresholds_kwh": DEMAND_THRESHOLDS_KWH,
            "efficiency_indicator": "Illustrative indicator derived from peak demand relative to total consumption; not an audited efficiency score",
            "disclaimer": "Synthetic demonstration data. No live electricity-grid measurements are used.",
        },
        "zones": analyzed,
    }


def get_single_zone_energy(zone_id: str, observations_override: Optional[List[Dict[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    zone = get_zone_by_id(zone_id)
    if zone is None:
        return None
    result = get_energy_observations(zone_id=zone_id, observations_override=observations_override)
    analysis = analyze_zone(zone, result["observations"])
    return {"analysis": analysis, "observations": result["observations"]}


def get_energy_overview(observations_override: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    data = get_all_zones_energy(observations_override)
    zones = data["zones"]
    values = [z for z in zones if z["energy_consumption_kwh"] is not None]
    total_consumption = round(sum(z["energy_consumption_kwh"] for z in values), 2)
    total_renewable = round(sum(z["renewable_energy_kwh"] or 0 for z in values), 2)
    renewable_pct = round(total_renewable / total_consumption * 100.0, 2) if total_consumption else 0.0
    peak = round(max((z["peak_demand_kw"] or 0 for z in values), default=0.0), 2)
    emissions = round(sum(z["estimated_carbon_emissions_kg"] or 0 for z in values), 2)
    return {
        "total_energy_consumption_kwh": total_consumption,
        "average_consumption_per_zone_kwh": round(total_consumption / len(values), 2) if values else 0.0,
        "peak_demand_kw": peak,
        "renewable_energy_percentage": renewable_pct,
        "estimated_carbon_emissions_kg": emissions,
        "monitored_zone_count": len(values),
        "data_status": data["data_status"],
        "is_synthetic": data["is_synthetic"],
        "data_source": data["data_source"],
        "emission_factor_kg_per_kwh": EMISSION_FACTOR_KG_PER_KWH,
    }


def get_energy_analytics(observations_override: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    data = get_all_zones_energy(observations_override)
    zones = data["zones"]
    category_counts = {"Low": 0, "Moderate": 0, "High": 0, "Very High": 0, "Unavailable": 0}
    for zone in zones:
        category_counts[zone["demand_category"]] = category_counts.get(zone["demand_category"], 0) + 1
    return {
        "data_status": data["data_status"],
        "is_synthetic": data["is_synthetic"],
        "data_source": data["data_source"],
        "labels": [z["zone_name"] for z in zones],
        "consumption_by_zone": [z["energy_consumption_kwh"] for z in zones],
        "renewable_by_zone": [z["renewable_energy_kwh"] for z in zones],
        "nonrenewable_by_zone": [
            round((z["energy_consumption_kwh"] or 0) - (z["renewable_energy_kwh"] or 0), 2)
            for z in zones
        ],
        "peak_demand_by_zone": [z["peak_demand_kw"] for z in zones],
        "emissions_by_zone": [z["estimated_carbon_emissions_kg"] for z in zones],
        "category_distribution": category_counts,
        "methodology": data["methodology"],
    }
