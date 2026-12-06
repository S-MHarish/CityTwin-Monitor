"""Focused Phase 7 unit, API, frontend-contract, and regression tests."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from app import create_app
from backend.agents.city_coordinator import CityIntelligenceCoordinator
from backend.agents.city_planning_agent import CityPlanningAgent
from backend.agents.energy_agent import EnergyIntelligenceAgent
from backend.agents.flood_agent import FloodIntelligenceAgent
from backend.agents.traffic_agent import TrafficIntelligenceAgent
from backend.models import (
    STATUS_CACHED,
    STATUS_LIVE,
    STATUS_NOT_CONNECTED,
    STATUS_SYNTHETIC,
    STATUS_UNAVAILABLE,
)
from backend.services.agent_validation_service import validate_agent_output
from config import Config


def make_agent_output(
    name,
    zones=None,
    findings=None,
    status="success",
    data_status=STATUS_SYNTHETIC,
):
    output = {
        "agent_name": name,
        "status": status,
        "summary": f"{name} deterministic result.",
        "affected_zones": zones or [],
        "key_findings": findings or [],
        "recommendations": [],
        "data_sources": [name + " test fixture"],
        "data_status": data_status,
        "confidence": "Qualitative; not statistically validated.",
        "response_source": "RULE_BASED_FALLBACK",
        "execution_duration_ms": 1.0,
        "generated_at": "2026-12-06T00:00:00+00:00",
        "data_provenance": {"test_fixture": data_status},
    }
    if status == "failed":
        output["error"] = {"type": "TestError", "message": "Test failure."}
    return output


def domain_fixtures():
    return {
        "traffic": make_agent_output(
            "Traffic Intelligence Agent",
            [{"zone_id": "t-nagar", "zone_name": "T. Nagar"}],
            ["T. Nagar is a synthetic traffic hotspot."],
        ),
        "flood": make_agent_output(
            "Flood Intelligence Agent",
            [{"zone_id": "t-nagar", "zone_name": "T. Nagar"}],
            ["T. Nagar has a modelled flood-risk indicator, not a confirmed flood."],
            data_status=STATUS_CACHED,
        ),
        "energy": make_agent_output(
            "Energy Intelligence Agent",
            [{"zone_id": "t-nagar", "zone_name": "T. Nagar"}],
            ["T. Nagar has high synthetic energy demand."],
        ),
    }


class AgentValidationTests(unittest.TestCase):
    def test_accepts_complete_structured_output_and_known_provenance(self):
        valid, errors = validate_agent_output(make_agent_output("Test Agent"))
        self.assertTrue(valid, errors)

    def test_rejects_missing_fields_invalid_status_and_bad_provenance(self):
        output = make_agent_output("Test Agent")
        del output["generated_at"]
        output["data_status"] = "FAKE"
        output["data_provenance"]["rainfall"] = "FAKE"
        valid, errors = validate_agent_output(output)
        self.assertFalse(valid)
        self.assertTrue(any("generated_at" in error for error in errors))
        self.assertTrue(any("data_status" in error for error in errors))
        self.assertTrue(any("rainfall" in error for error in errors))

    def test_rejects_non_json_nan_and_invalid_nested_fields_without_raising(self):
        output = make_agent_output("Test Agent")
        output["execution_duration_ms"] = float("nan")
        output["affected_zones"] = None
        valid, errors = validate_agent_output(output)
        self.assertFalse(valid)
        self.assertTrue(any("finite" in error for error in errors))
        self.assertTrue(any("affected_zones" in error for error in errors))


class DomainAgentTests(unittest.TestCase):
    def test_traffic_agent_uses_existing_analytics_and_synthetic_provenance(self):
        analytics = {
            "data_status": STATUS_SYNTHETIC,
            "data_source": "Phase 4 test observations",
            "is_synthetic": True,
        }
        hotspots = {
            "hotspots": [{
                "zone_id": "t-nagar",
                "zone_name": "T. Nagar",
                "congestion_score": 91.0,
                "congestion_category": "Severe congestion",
                "road_utilization_pct": 92.5,
                "average_speed_kmh": 14.5,
            }]
        }
        recommendations = {"recommendations": [{"recommendation": "Review signal timing."}]}
        with patch("backend.agents.traffic_agent.get_traffic_analytics", return_value=analytics), \
                patch("backend.agents.traffic_agent.detect_traffic_hotspots", return_value=hotspots), \
                patch("backend.agents.traffic_agent.generate_traffic_recommendations", return_value=recommendations):
            output = TrafficIntelligenceAgent().run()
        self.assertEqual(output["data_status"], STATUS_SYNTHETIC)
        self.assertEqual(output["data_provenance"]["traffic_observations"], STATUS_SYNTHETIC)
        self.assertEqual(output["affected_zones"][0]["zone_id"], "t-nagar")
        self.assertTrue(validate_agent_output(output)[0])

    def test_flood_agent_keeps_risk_modelled_and_reports_source_statuses(self):
        analytics = {
            "data_source": "Open-Meteo",
            "source_availability": {
                "Open-Meteo Rainfall": STATUS_CACHED,
                "OSM Water Bodies": STATUS_LIVE,
                "Terrain / Elevation": STATUS_UNAVAILABLE,
                "Demo Zone Context": STATUS_SYNTHETIC,
            },
        }
        hotspot = {
            "hotspots": [{
                "zone_id": "velachery",
                "zone_name": "Velachery",
                "risk_score": 63.0,
                "risk_category": "High",
                "contributing_factors": ["City-level rainfall context"],
            }]
        }
        with patch("backend.agents.flood_agent.get_current_weather", return_value={"status": STATUS_CACHED, "observation": {}}), \
                patch("backend.agents.flood_agent.get_weather_forecast", return_value={"status": STATUS_CACHED, "forecast": {}}), \
                patch("backend.agents.flood_agent.get_flood_analytics", return_value=analytics), \
                patch("backend.agents.flood_agent.detect_flood_hotspots", return_value=hotspot), \
                patch("backend.agents.flood_agent.generate_flood_recommendations", return_value={"recommendations": []}):
            output = FloodIntelligenceAgent().run()
        self.assertEqual(output["data_status"], STATUS_CACHED)
        self.assertEqual(output["data_provenance"]["osm_water_bodies"], STATUS_LIVE)
        self.assertEqual(output["data_provenance"]["approximate_demo_zone_context"], STATUS_SYNTHETIC)
        self.assertIn("modelled", output["key_findings"][0].lower())
        self.assertNotIn("confirmed flood", output["key_findings"][0].lower())

    def test_flood_agent_is_partial_when_rainfall_is_unavailable(self):
        analytics = {
            "data_source": "Open-Meteo",
            "source_availability": {
                "Open-Meteo Rainfall": STATUS_UNAVAILABLE,
                "OSM Water Bodies": STATUS_UNAVAILABLE,
                "Demo Zone Context": STATUS_SYNTHETIC,
            },
        }
        with patch("backend.agents.flood_agent.get_current_weather", return_value={"status": STATUS_UNAVAILABLE, "observation": None, "source": "Mock", "error": "unavailable"}), \
                patch("backend.agents.flood_agent.get_weather_forecast") as forecast_mock, \
                patch("backend.agents.flood_agent.get_flood_analytics", return_value=analytics), \
                patch("backend.agents.flood_agent.detect_flood_hotspots", return_value={"hotspots": []}), \
                patch("backend.agents.flood_agent.generate_flood_recommendations", return_value={"recommendations": []}):
            output = FloodIntelligenceAgent().run()
        forecast_mock.assert_not_called()
        self.assertEqual(output["status"], "partial")
        self.assertEqual(output["data_status"], STATUS_UNAVAILABLE)
        self.assertFalse(output["affected_zones"])

    def test_energy_agent_uses_peak_renewable_and_emissions_facts(self):
        analytics = {
            "labels": ["T. Nagar"],
            "consumption_by_zone": [30000],
            "peak_demand_by_zone": [4500],
            "renewable_by_zone": [6000],
            "emissions_by_zone": [20640],
            "data_status": STATUS_SYNTHETIC,
            "data_source": "Phase 6 test data",
            "is_synthetic": True,
        }
        with patch("backend.agents.energy_agent.get_energy_analytics", return_value=analytics), \
                patch("backend.agents.energy_agent.generate_energy_recommendations", return_value={"recommendations": []}):
            output = EnergyIntelligenceAgent().run()
        self.assertEqual(output["data_status"], STATUS_SYNTHETIC)
        self.assertEqual(output["affected_zones"][0]["zone_id"], "t-nagar")
        self.assertIn("4500 kW peak demand", output["key_findings"][0])
        self.assertIn("6000 kWh renewable contribution", output["key_findings"][0])

    def test_agent_service_exception_is_explicit_partial_failure(self):
        with patch("backend.agents.traffic_agent.get_traffic_analytics", side_effect=RuntimeError("private details")):
            output = TrafficIntelligenceAgent().run()
        self.assertEqual(output["status"], "failed")
        self.assertEqual(output["error"]["type"], "RuntimeError")
        self.assertNotIn("private details", output["error"]["message"])
        self.assertTrue(validate_agent_output(output)[0])


class CityPlanningTests(unittest.TestCase):
    def test_overlapping_zones_include_evidence_and_linked_recommendations(self):
        domains = domain_fixtures()
        output = CityPlanningAgent().run(**domains)
        self.assertEqual(len(output["cross_domain_findings"]), 1)
        finding = output["cross_domain_findings"][0]
        self.assertEqual(set(finding["related_domains"]), {"traffic", "flood", "energy"})
        self.assertEqual(finding["priority"], "High")
        self.assertTrue(finding["evidence"]["flood"]["findings"])
        for recommendation in output["recommendations"]:
            self.assertTrue(recommendation["supporting_findings"])
            self.assertTrue(all(isinstance(text, str) for text in recommendation["supporting_findings"]))

    def test_failed_or_missing_sources_are_excluded_and_listed(self):
        domains = domain_fixtures()
        domains["traffic"] = make_agent_output(
            "Traffic Intelligence Agent", status="failed", data_status=STATUS_UNAVAILABLE
        )
        domains["flood"] = None
        output = CityPlanningAgent().run(**domains)
        self.assertFalse(output["cross_domain_findings"])
        self.assertIn("Traffic Intelligence Agent did not provide usable validated findings.", output["missing_data"])
        self.assertIn("Flood Intelligence Agent did not provide usable validated findings.", output["missing_data"])
        self.assertTrue(validate_agent_output(output)[0])


class GeminiTests(unittest.TestCase):
    def setUp(self):
        self.report = {
            "overall_summary": "Validated deterministic findings are available.",
            "traffic_findings": {"key_findings": ["T. Nagar has a traffic indicator."]},
            "flood_findings": {"key_findings": ["Flood risk is modelled, not confirmed."]},
            "energy_findings": {"key_findings": ["Energy data is synthetic."]},
            "cross_domain_analysis": [],
            "priority_zones": ["T. Nagar"],
            "missing_data": [],
            "limitations": [],
        }

    def test_missing_credentials_falls_back_without_http(self):
        with patch.object(Config, "GEMINI_API_KEY", ""), \
                patch("backend.services.gemini_service.requests.post") as post:
            result = __import__("backend.services.gemini_service", fromlist=["refine_report_summary"]).refine_report_summary(self.report)
        self.assertEqual(result["response_source"], "RULE_BASED_FALLBACK")
        self.assertEqual(result["model_status"], "NOT_CONFIGURED")
        post.assert_not_called()

    def test_gemini_timeout_and_http_failures_fall_back(self):
        import requests
        from backend.services.gemini_service import refine_report_summary

        for failure in (requests.Timeout(), requests.HTTPError("mock failure")):
            with patch.object(Config, "GEMINI_API_KEY", "test-key"), \
                    patch("backend.services.gemini_service.requests.post", side_effect=failure):
                result = refine_report_summary(self.report)
            self.assertEqual(result["response_source"], "RULE_BASED_FALLBACK")
            self.assertEqual(result["model_status"], "UNAVAILABLE")

    def test_malformed_and_unsupported_model_output_fall_back(self):
        import requests
        from backend.services.gemini_service import refine_report_summary

        with patch.object(Config, "GEMINI_API_KEY", "test-key"), \
                patch("backend.services.gemini_service.requests.post") as post:
            post.return_value.json.return_value = {"candidates": [{"content": {"parts": [{"text": "not json"}]}}]}
            malformed = refine_report_summary(self.report)
            post.return_value.json.return_value = {"candidates": [{"content": {"parts": [{"text": json.dumps({"summary": "Flooding is confirmed."})}]}}]}
            unsupported = refine_report_summary(self.report)
        self.assertEqual(malformed["response_source"], "RULE_BASED_FALLBACK")
        self.assertEqual(malformed["model_status"], "MALFORMED_OUTPUT")
        self.assertEqual(unsupported["model_status"], "INVALID_OUTPUT")
        self.assertNotIn("test-key", json.dumps(malformed))

    def test_valid_summary_is_marked_ai_model_and_has_timeout(self):
        from backend.services.gemini_service import refine_report_summary

        result_payload = {"candidates": [{"content": {"parts": [{"text": json.dumps({
            "summary": "Validated findings cover T. Nagar; key limitations remain."
        })}]}}]}
        with patch.object(Config, "GEMINI_API_KEY", "test-key"), \
                patch("backend.services.gemini_service.requests.post") as post:
            post.return_value.json.return_value = result_payload
            result = refine_report_summary(self.report)
        self.assertEqual(result["response_source"], "AI_MODEL")
        self.assertLessEqual(post.call_args.kwargs["timeout"], 12)


class CoordinatorTests(unittest.TestCase):
    def setUp(self):
        self.domains = domain_fixtures()

    def _mock_domain_agents(self, traffic_output=None):
        traffic = patch("backend.agents.city_coordinator.TrafficIntelligenceAgent")
        flood = patch("backend.agents.city_coordinator.FloodIntelligenceAgent")
        energy = patch("backend.agents.city_coordinator.EnergyIntelligenceAgent")
        traffic_class = traffic.start()
        flood_class = flood.start()
        energy_class = energy.start()
        self.addCleanup(traffic.stop)
        self.addCleanup(flood.stop)
        self.addCleanup(energy.stop)
        traffic_class.name = "Traffic Intelligence Agent"
        flood_class.name = "Flood Intelligence Agent"
        energy_class.name = "Energy Intelligence Agent"
        traffic_class.return_value.run.return_value = traffic_output or self.domains["traffic"]
        flood_class.return_value.run.return_value = self.domains["flood"]
        energy_class.return_value.run.return_value = self.domains["energy"]

    def test_report_generation_has_provenance_and_no_false_success(self):
        self._mock_domain_agents()
        with patch("backend.agents.city_coordinator.get_db_status", return_value={"status": STATUS_NOT_CONNECTED}), \
                patch("backend.agents.city_coordinator.refine_report_summary", return_value={
                    "response_source": "RULE_BASED_FALLBACK",
                    "model_status": "NOT_CONFIGURED",
                    "model": "gemini-test",
                }):
            coordinator = CityIntelligenceCoordinator()
            report = coordinator.run()
        self.assertEqual(report["overall_status"], "successful")
        self.assertEqual(report["source_data_status"]["database"], STATUS_NOT_CONNECTED)
        self.assertEqual(report["source_data_status"]["flood"], STATUS_CACHED)
        self.assertEqual(report["data_status"], STATUS_SYNTHETIC)
        self.assertTrue(validate_agent_output(report)[0])
        self.assertIn("city_planning", report["agent_execution_status"])
        self.assertTrue(report["cross_domain_analysis"])
        self.assertIn("execution_duration_ms", report)

    def test_partial_agent_failure_is_reported_and_planner_receives_only_valid_data(self):
        with patch("backend.agents.city_coordinator.TrafficIntelligenceAgent") as traffic_class, \
                patch("backend.agents.city_coordinator.FloodIntelligenceAgent") as flood_class, \
                patch("backend.agents.city_coordinator.EnergyIntelligenceAgent") as energy_class, \
                patch("backend.agents.city_coordinator.get_db_status", return_value={"status": STATUS_NOT_CONNECTED}), \
                patch("backend.agents.city_coordinator.refine_report_summary", return_value={
                    "response_source": "RULE_BASED_FALLBACK",
                    "model_status": "NOT_CONFIGURED",
                    "model": "gemini-test",
                }):
            traffic_class.name = "Traffic Intelligence Agent"
            traffic_class.return_value.run.side_effect = RuntimeError("internal detail")
            flood_class.name = "Flood Intelligence Agent"
            flood_class.return_value.run.return_value = self.domains["flood"]
            energy_class.name = "Energy Intelligence Agent"
            energy_class.return_value.run.return_value = self.domains["energy"]
            report = CityIntelligenceCoordinator().run()
        self.assertEqual(report["overall_status"], "partial")
        self.assertIn("traffic", report["required_agent_failures"])
        self.assertEqual(report["traffic_findings"]["status"], "failed")
        self.assertEqual(report["agent_execution_status"]["city_planning"], "partial")

    def test_invalid_agent_output_is_replaced_by_explicit_validation_failure(self):
        self._mock_domain_agents(traffic_output={"status": "success"})
        with patch("backend.agents.city_coordinator.get_db_status", return_value={"status": STATUS_NOT_CONNECTED}), \
                patch("backend.agents.city_coordinator.refine_report_summary", return_value={
                    "response_source": "RULE_BASED_FALLBACK",
                    "model_status": "NOT_CONFIGURED",
                    "model": "gemini-test",
                }):
            report = CityIntelligenceCoordinator().run()
        self.assertEqual(report["overall_status"], "partial")
        self.assertEqual(report["traffic_findings"]["error"]["type"], "OutputValidationError")
        self.assertIn("traffic", report["validation_errors"])

    def test_duplicate_concurrent_execution_is_rejected(self):
        coordinator = CityIntelligenceCoordinator()
        self.assertTrue(coordinator.lock.acquire(blocking=False))
        try:
            result = coordinator.run()
        finally:
            coordinator.lock.release()
        self.assertEqual(result["status"], "in_progress")
        self.assertFalse(result["success"])


class AgentApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        self.outputs = domain_fixtures()

    def test_every_agent_endpoint_uses_expected_response_envelope(self):
        with patch("backend.routes.agent_routes.TrafficIntelligenceAgent") as traffic, \
                patch("backend.routes.agent_routes.FloodIntelligenceAgent") as flood, \
                patch("backend.routes.agent_routes.EnergyIntelligenceAgent") as energy, \
                patch("backend.services.city_intelligence_service.get_latest_report", return_value=None):
            traffic.return_value.run.return_value = self.outputs["traffic"]
            flood.return_value.run.return_value = self.outputs["flood"]
            energy.return_value.run.return_value = self.outputs["energy"]
            for path in (
                "/api/agents/status",
                "/api/agents",
                "/api/agents/results",
                "/api/agents/traffic",
                "/api/agents/flood",
                "/api/agents/energy",
                "/api/agents/city-planning",
                "/api/city-intelligence/report",
            ):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200, path)
                payload = response.get_json()
                self.assertTrue(payload["success"], path)
                self.assertIn("data", payload, path)

    def test_analysis_endpoints_and_duplicate_status(self):
        with patch("backend.routes.agent_routes.run_city_intelligence", return_value={
            "overall_status": "successful", "response_source": "RULE_BASED_FALLBACK"
        }):
            response = self.client.post("/api/city-intelligence/analyze", json={})
            run_response = self.client.post("/api/agents/run", json={})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(run_response.status_code, 200)

        with patch("backend.routes.agent_routes.run_city_intelligence", return_value={
            "status": "in_progress", "message": "Already running"
        }):
            duplicate = self.client.post("/api/city-intelligence/analyze", json={})
        self.assertEqual(duplicate.status_code, 202)
        self.assertEqual(duplicate.get_json()["data"]["status"], "in_progress")

    def test_invalid_analysis_request_bodies_return_400(self):
        malformed = self.client.post(
            "/api/agents/run",
            data="{broken",
            content_type="application/json",
        )
        non_object = self.client.post("/api/city-intelligence/analyze", json=[])
        unsupported = self.client.post("/api/agents/run", json={"force": True})
        self.assertEqual(malformed.status_code, 400)
        self.assertEqual(non_object.status_code, 400)
        self.assertEqual(unsupported.status_code, 400)

    def test_partial_individual_agent_uses_207_and_keeps_structured_result(self):
        partial = make_agent_output(
            "Traffic Intelligence Agent",
            status="partial",
            data_status=STATUS_UNAVAILABLE,
        )
        with patch("backend.routes.agent_routes.TrafficIntelligenceAgent") as traffic:
            traffic.return_value.run.return_value = partial
            response = self.client.get("/api/agents/traffic")
        self.assertEqual(response.status_code, 207)
        self.assertEqual(response.get_json()["data"]["status"], "partial")


class FrontendContractTests(unittest.TestCase):
    def test_command_center_calls_api_and_renders_safely(self):
        root = Path(__file__).resolve().parents[1]
        script = (root / "frontend" / "js" / "agents.js").read_text(encoding="utf-8")
        markup = (root / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertIn('"/api/city-intelligence/analyze"', script)
        self.assertIn('"/api/agents/status"', script)
        self.assertNotIn("innerHTML", script)
        for element_id in (
            "trafficAgentStatus",
            "floodAgentStatus",
            "energyAgentStatus",
            "planningAgentStatus",
            "coordinatorAgentStatus",
            "crossDomainList",
            "coordinatorReport",
        ):
            self.assertIn(f'id="{element_id}"', markup)


class PhaseRegressionTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

    def test_phase_1_to_6_read_endpoints_remain_available(self):
        weather = {
            "status": STATUS_LIVE,
            "source": "Mock Open-Meteo",
            "observation": {
                "rainfall": 0.0,
                "precipitation": 0.0,
                "observation_time": "2026-12-06T00:00:00Z",
                "retrieved_at": "2026-12-06T00:00:00Z",
                "source": "Mock Open-Meteo",
            },
            "error": None,
        }
        forecast = {
            "status": STATUS_LIVE,
            "source": "Mock Open-Meteo",
            "forecast": {"hourly_forecast": []},
            "error": None,
        }
        geographic = {
            "status": STATUS_UNAVAILABLE,
            "source": "Mock Overpass",
            "count": 0,
            "features": [],
            "error": "Mocked unavailable",
        }
        paths = [
            "/health", "/api/system/info", "/api/system/status",
            "/api/city/overview", "/api/city/zones", "/api/city/markers", "/api/city/metadata",
            "/api/data/weather/current", "/api/data/weather/forecast", "/api/data/geographic/features",
            "/api/data/sources", "/api/data/status", "/api/data/overview",
            "/api/traffic/overview", "/api/traffic/zones", "/api/traffic/hotspots",
            "/api/traffic/analytics", "/api/traffic/map", "/api/traffic/recommendations",
            "/api/flood/overview", "/api/flood/zones", "/api/flood/hotspots",
            "/api/flood/rainfall", "/api/flood/map", "/api/flood/analytics", "/api/flood/recommendations",
            "/api/energy/overview", "/api/energy/zones", "/api/energy/high-demand",
            "/api/energy/map", "/api/energy/analytics", "/api/energy/recommendations",
            "/api/energy/data-status",
        ]
        with patch("backend.routes.data_routes.get_current_weather", return_value=weather), \
                patch("backend.routes.data_routes.get_weather_forecast", return_value=forecast), \
                patch("backend.routes.data_routes.get_geographic_features", return_value=geographic), \
                patch("backend.routes.data_routes.get_data_pipeline_status", return_value={"status": "mocked"}), \
                patch("backend.services.city_aggregation_service.get_current_weather", return_value=weather), \
                patch("backend.services.city_aggregation_service.get_geographic_features", return_value=geographic), \
                patch("backend.services.flood_service.get_current_weather", return_value=weather), \
                patch("backend.services.flood_service.get_weather_forecast", return_value=forecast), \
                patch("backend.services.flood_service.get_geographic_features", return_value=geographic):
            for path in paths:
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200, path)
                self.assertTrue(response.get_json()["success"], path)


if __name__ == "__main__":
    unittest.main()
