"""Deterministic energy optimization recommendations."""

from typing import Any, Dict, List

from backend.services.energy_analysis_service import get_all_zones_energy


def generate_energy_recommendations() -> Dict[str, Any]:
    data = get_all_zones_energy()
    recommendations: List[Dict[str, Any]] = []

    for zone in sorted(data["zones"], key=lambda z: z["energy_consumption_kwh"] or -1, reverse=True):
        consumption = zone["energy_consumption_kwh"]
        if consumption is None:
            continue
        if zone["demand_category"] in {"High", "Very High"}:
            recommendations.append({
                "recommendation_title": "Investigate high-demand facilities and peak-load management",
                "zone_name": zone["zone_name"],
                "zone_id": zone["zone_id"],
                "reason": f"{zone['demand_category']} synthetic demand category at {consumption:,.2f} kWh.",
                "expected_benefit": "Potential to reduce peak demand and improve load management; savings are not guaranteed.",
                "priority": "High",
                "supporting_data": {
                    "energy_consumption_kwh": consumption,
                    "peak_demand_kw": zone["peak_demand_kw"],
                    "renewable_contribution_pct": zone["renewable_contribution_pct"],
                    "estimated_emissions_kg": zone["estimated_carbon_emissions_kg"],
                },
                "data_status": zone["data_status"],
            })
            recommendations.append({
                "recommendation_title": "Evaluate energy-efficient street lighting and building controls",
                "zone_name": zone["zone_name"],
                "zone_id": zone["zone_id"],
                "reason": "High/very-high zone demand makes an audit a useful prioritization step.",
                "expected_benefit": "Potential qualitative reduction in consumption and peak load through verified efficiency projects.",
                "priority": "High",
                "supporting_data": {"efficiency_indicator": zone["energy_efficiency_indicator"]},
                "data_status": zone["data_status"],
            })
        if (zone["renewable_contribution_pct"] or 0) < 20:
            recommendations.append({
                "recommendation_title": "Assess rooftop solar and renewable integration potential",
                "zone_name": zone["zone_name"],
                "zone_id": zone["zone_id"],
                "reason": f"Synthetic renewable contribution is {zone['renewable_contribution_pct']:.2f}%, below 20%.",
                "expected_benefit": "May reduce dependence on non-renewable grid supply and estimated carbon emissions.",
                "priority": "Medium",
                "supporting_data": {"renewable_contribution_pct": zone["renewable_contribution_pct"]},
                "data_status": zone["data_status"],
            })

    return {
        "data_status": data["data_status"],
        "is_synthetic": data["is_synthetic"],
        "data_source": data["data_source"],
        "recommendations": recommendations,
        "disclaimer": "Rule-based recommendations only; no guaranteed savings or real utility analysis.",
    }
