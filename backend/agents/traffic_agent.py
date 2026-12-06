"""Traffic domain agent using existing Phase 4 deterministic analytics."""

import time

from backend.agents.base_agent import base_output
from backend.services.traffic_analysis_service import get_traffic_analytics
from backend.services.traffic_hotspot_service import detect_traffic_hotspots
from backend.services.traffic_recommendation_service import generate_traffic_recommendations


class TrafficIntelligenceAgent:
    name = "Traffic Intelligence Agent"

    def run(self):
        started = time.perf_counter()
        try:
            analytics = get_traffic_analytics()
            hotspots = detect_traffic_hotspots()
            recommendations = generate_traffic_recommendations()
            affected = [
                {"zone_id": z["zone_id"], "zone_name": z["zone_name"], "congestion_score": z["congestion_score"], "congestion_category": z["congestion_category"]}
                for z in hotspots["hotspots"]
            ]
            findings = []
            for zone in hotspots["hotspots"][:5]:
                findings.append(
                    f"{zone['zone_name']} is ranked as {zone['congestion_category']} "
                    f"congestion (score {zone['congestion_score']}); utilization "
                    f"{zone['road_utilization_pct']}% and average speed "
                    f"{zone['average_speed_kmh']} km/h."
                )
            if not affected:
                findings.append("No zones exceeded the configured congestion hotspot threshold.")
            return base_output(
                self.name,
                "success" if analytics["data_status"] != "UNAVAILABLE" else "partial",
                f"{len(affected)} traffic hotspot zone(s) identified from synthetic or available observations.",
                affected,
                findings,
                [r["recommendation"] for r in recommendations["recommendations"]][:8],
                [analytics["data_source"]],
                analytics["data_status"],
                "Limited; existing observations are synthetic demonstration data, not live traffic measurements"
                if analytics.get("is_synthetic")
                else "Based on available validated observations; not statistically validated",
                execution_duration_ms=(time.perf_counter() - started) * 1000,
                data_provenance={"traffic_observations": analytics["data_status"]},
            )
        except Exception as exc:
            return base_output(
                self.name,
                "failed",
                "Traffic analysis could not be completed.",
                [],
                [f"Execution error: {type(exc).__name__}"],
                ["Investigate traffic data and retry analysis."],
                ["Phase 4 traffic services"],
                "UNAVAILABLE",
                "Low",
                execution_duration_ms=(time.perf_counter() - started) * 1000,
                error={"type": type(exc).__name__, "message": "Traffic analysis failed."},
            )
