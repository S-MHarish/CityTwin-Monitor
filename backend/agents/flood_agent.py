"""Flood domain agent using existing Phase 5 prototype analytics."""

import time

from backend.agents.base_agent import base_output
from backend.services.flood_analysis_service import get_flood_analytics
from backend.services.flood_hotspot_service import detect_flood_hotspots
from backend.services.flood_recommendation_service import generate_flood_recommendations
from backend.services.weather_service import get_current_weather, get_weather_forecast


class FloodIntelligenceAgent:
    name = "Flood Intelligence Agent"

    def run(self):
        started = time.perf_counter()
        try:
            weather = get_current_weather()
            forecast = (
                get_weather_forecast()
                if weather.get("status") != "UNAVAILABLE"
                else {
                    "status": "UNAVAILABLE",
                    "source": weather.get("source"),
                    "forecast": None,
                    "error": weather.get("error"),
                }
            )
            analytics = get_flood_analytics(weather, forecast)
            hotspots = detect_flood_hotspots(weather, forecast)
            recommendations = generate_flood_recommendations(weather, forecast)
            affected = [
                {
                    "zone_id": z["zone_id"],
                    "zone_name": z["zone_name"],
                    "risk_score": z["risk_score"],
                    "risk_category": z["risk_category"],
                }
                for z in hotspots["hotspots"]
                if z["risk_category"] in {"High", "Very High"}
            ]
            findings = []
            for zone in hotspots["hotspots"][:5]:
                if zone["risk_score"] is not None:
                    findings.append(
                        f"{zone['zone_name']} has a modelled risk indicator of "
                        f"{zone['risk_score']} ({zone['risk_category']}); "
                        f"{'; '.join(zone['contributing_factors'][:3])}."
                    )
            if not findings:
                findings.append("No sufficient flood-risk observations are available.")
            rainfall_status = analytics["source_availability"].get(
                "Open-Meteo Rainfall", "UNAVAILABLE"
            )
            geographic_status = analytics["source_availability"].get(
                "OSM Water Bodies", "UNAVAILABLE"
            )
            return base_output(
                self.name,
                "success" if rainfall_status != "UNAVAILABLE" else "partial",
                (
                    f"{len(affected)} zone(s) have High or Very High modelled flood-risk indicators; "
                    "these are not confirmed floods."
                    if rainfall_status != "UNAVAILABLE"
                    else "Rainfall is unavailable; no flood-risk conclusion can be established."
                ),
                affected,
                findings,
                [r["recommendation"] for r in recommendations["recommendations"]][:8],
                [
                    analytics["data_source"] or "Open-Meteo rainfall",
                    "Phase 2 demo zone context",
                ],
                rainfall_status,
                "Reduced; modelled indicator, approximate geographic context, and no verified terrain/elevation",
                execution_duration_ms=(time.perf_counter() - started) * 1000,
                data_provenance={
                    "city_level_rainfall": rainfall_status,
                    "osm_water_bodies": geographic_status,
                    "approximate_demo_zone_context": "SYNTHETIC",
                    "terrain_elevation": "UNAVAILABLE",
                },
            )
        except Exception as exc:
            return base_output(
                self.name,
                "failed",
                "Flood analysis could not be completed.",
                [],
                [f"Execution error: {type(exc).__name__}"],
                ["Retry rainfall and geographic data collection."],
                ["Phase 5 flood services"],
                "UNAVAILABLE",
                "Low",
                execution_duration_ms=(time.perf_counter() - started) * 1000,
                error={"type": type(exc).__name__, "message": "Flood analysis failed."},
            )
