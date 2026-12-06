"""Energy domain agent using existing Phase 6 synthetic analytics."""

import time

from backend.agents.base_agent import base_output
from backend.services.city_service import get_all_zones
from backend.services.energy_analysis_service import get_energy_analytics
from backend.services.energy_recommendation_service import generate_energy_recommendations


class EnergyIntelligenceAgent:
    name = "Energy Intelligence Agent"

    def run(self):
        started = time.perf_counter()
        try:
            analytics = get_energy_analytics()
            recommendations = generate_energy_recommendations()
            affected = []
            findings = []
            zone_ids = {
                zone["zone_name"].casefold(): zone["zone_id"]
                for zone in get_all_zones()
            }
            for zone_name, consumption, demand, renewable, emissions in zip(
                analytics["labels"],
                analytics["consumption_by_zone"],
                analytics["peak_demand_by_zone"],
                analytics["renewable_by_zone"],
                analytics["emissions_by_zone"],
            ):
                zone_consumption = consumption or 0
                if zone_consumption >= 28000:
                    category = "Very High"
                elif zone_consumption >= 22000:
                    category = "High"
                else:
                    continue
                affected.append({
                    "zone_id": zone_ids.get(zone_name.casefold()),
                    "zone_name": zone_name,
                    "energy_consumption_kwh": zone_consumption,
                    "peak_demand_kw": demand,
                    "renewable_energy_kwh": renewable,
                    "estimated_emissions_kg": emissions,
                    "demand_category": category,
                })
                findings.append(
                    f"{zone_name} has {zone_consumption} kWh synthetic consumption, "
                    f"{demand} kW peak demand, {renewable} kWh renewable contribution, "
                    f"and {emissions} kg estimated emissions."
                )
            if not affected:
                findings.append("No zone reached the configured High or Very High demand thresholds.")
            return base_output(
                self.name,
                "success" if analytics["data_status"] != "UNAVAILABLE" else "partial",
                f"{len(affected)} high-demand zone(s) identified from synthetic Phase 6 observations.",
                affected,
                findings,
                [r["recommendation_title"] + ": " + r["reason"] for r in recommendations["recommendations"]][:8],
                [analytics["data_source"]],
                analytics["data_status"],
                "Within-dataset comparison only; synthetic data is not a measurement of live grid conditions",
                execution_duration_ms=(time.perf_counter() - started) * 1000,
                data_provenance={"energy_observations": analytics["data_status"]},
            )
        except Exception as exc:
            return base_output(
                self.name,
                "failed",
                "Energy analysis could not be completed.",
                [],
                [f"Execution error: {type(exc).__name__}"],
                ["Retry the Phase 6 energy dataset."],
                ["Phase 6 energy services"],
                "UNAVAILABLE",
                "Low",
                execution_duration_ms=(time.perf_counter() - started) * 1000,
                error={"type": type(exc).__name__, "message": "Energy analysis failed."},
            )
