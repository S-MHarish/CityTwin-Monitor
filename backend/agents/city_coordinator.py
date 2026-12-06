"""Central coordinator for validated, partial-capable city intelligence reports."""

import threading
import time
import logging
from typing import Any, Dict, Type

from backend.agents.base_agent import base_output, utc_now
from backend.agents.city_planning_agent import CityPlanningAgent
from backend.agents.energy_agent import EnergyIntelligenceAgent
from backend.agents.flood_agent import FloodIntelligenceAgent
from backend.agents.traffic_agent import TrafficIntelligenceAgent
from backend.services.agent_validation_service import validate_agent_output
from backend.services.database_service import get_db_status
from backend.services.gemini_service import refine_report_summary

_logger = logging.getLogger(__name__)


class CityIntelligenceCoordinator:
    """Run each domain agent once, validate outputs, and create a partial-capable report."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.latest_report = None

    @staticmethod
    def _failed_output(name: str, error_type: str, message: str) -> Dict[str, Any]:
        return base_output(
            name,
            "failed",
            f"{name} could not provide a valid result.",
            [],
            [],
            [],
            [name],
            "UNAVAILABLE",
            "No findings available.",
            error={"type": error_type, "message": message},
        )

    def _run_and_validate(self, agent_class: Type[Any], key: str):
        started = time.perf_counter()
        _logger.info("agent_execution_started agent=%s", key)
        try:
            output = agent_class().run()
        except Exception as exc:
            from backend.services.operations_service import record_agent_failure
            record_agent_failure()
            duration_ms = round((time.perf_counter() - started) * 1000, 2)
            _logger.warning(
                "agent_execution_failed agent=%s error_type=%s duration_ms=%.2f",
                key,
                type(exc).__name__,
                duration_ms,
            )
            output = self._failed_output(
                agent_class.name,
                type(exc).__name__,
                f"{agent_class.name} execution failed.",
            )
            output["execution_duration_ms"] = duration_ms
            return output, [f"{key} execution raised {type(exc).__name__}."]

        valid, errors = validate_agent_output(output)
        if not valid:
            from backend.services.operations_service import record_agent_failure
            record_agent_failure()
            _logger.warning(
                "agent_output_invalid agent=%s error_count=%d",
                key,
                len(errors),
            )
            failed = self._failed_output(
                agent_class.name,
                "OutputValidationError",
                "Agent output did not satisfy the required schema.",
            )
            failed["validation_errors"] = errors
            failed["execution_duration_ms"] = round(
                (time.perf_counter() - started) * 1000, 2
            )
            return failed, errors
        _logger.info(
            "agent_execution_completed agent=%s status=%s duration_ms=%.2f",
            key,
            output.get("status"),
            output.get("execution_duration_ms", 0.0),
        )
        return output, []

    def run(self) -> Dict[str, Any]:
        if not self.lock.acquire(blocking=False):
            return {
                "success": False,
                "status": "in_progress",
                "message": "A city intelligence analysis is already running.",
            }

        started = time.perf_counter()
        try:
            agent_classes = {
                "traffic": TrafficIntelligenceAgent,
                "flood": FloodIntelligenceAgent,
                "energy": EnergyIntelligenceAgent,
            }
            agent_results: Dict[str, Dict[str, Any]] = {}
            validation_errors: Dict[str, Any] = {}
            required_failures = []
            for key, agent_class in agent_classes.items():
                output, errors = self._run_and_validate(agent_class, key)
                agent_results[key] = output
                if errors:
                    validation_errors[key] = errors
                if output["status"] == "failed":
                    required_failures.append(key)

            try:
                planning_started = time.perf_counter()
                planning = CityPlanningAgent().run(
                    agent_results["traffic"],
                    agent_results["flood"],
                    agent_results["energy"],
                )
                planning_valid, planning_errors = validate_agent_output(planning)
            except Exception as exc:
                planning = self._failed_output(
                    CityPlanningAgent.name,
                    type(exc).__name__,
                    "City Planning Agent execution failed.",
                )
                planning["execution_duration_ms"] = round(
                    (time.perf_counter() - planning_started) * 1000, 2
                )
                planning_valid, planning_errors = validate_agent_output(planning)
            if not planning_valid:
                validation_errors["city_planning"] = planning_errors
                planning = self._failed_output(
                    CityPlanningAgent.name,
                    "OutputValidationError",
                    "City Planning Agent output did not satisfy the required schema.",
                )
                planning["validation_errors"] = planning_errors
            if planning["status"] == "failed":
                required_failures.append("city_planning")

            all_results = {**agent_results, "city_planning": planning}
            execution_status = {
                key: {
                    "status": output["status"],
                    "execution_duration_ms": output["execution_duration_ms"],
                    "error": output.get("error"),
                }
                for key, output in all_results.items()
            }
            all_successful = (
                not required_failures
                and all(output["status"] == "success" for output in all_results.values())
            )
            overall_status = "successful" if all_successful else "partial"
            priority_zones = sorted({
                zone["zone_name"]
                for output in agent_results.values()
                for zone in output.get("affected_zones", [])
                if isinstance(zone, dict) and zone.get("zone_name")
            })

            missing_data = list(planning.get("missing_data", []))
            for key, output in agent_results.items():
                if output["data_status"] == "UNAVAILABLE":
                    missing_data.append(
                        f"{output['agent_name']} source data is unavailable; its findings are incomplete."
                    )

            limitations = list(planning.get("limitations", []))
            limitations.extend([
                "Zone boundaries and demonstration geographic context are approximate.",
                "No causal inference or statistical validation is performed.",
                "High modelled flood risk is not a confirmed flood or emergency alert.",
                "Energy emissions are estimates using an assumed emissions factor.",
            ])
            try:
                database_status = get_db_status().get("status", "UNAVAILABLE")
                if database_status not in {
                    "LIVE", "CACHED", "SYNTHETIC", "UNAVAILABLE", "NOT_CONNECTED"
                }:
                    database_status = "UNAVAILABLE"
                    database_error = {
                        "type": "InvalidStatus",
                        "message": "Database service returned an unsupported status.",
                    }
                else:
                    database_error = None
            except Exception as exc:
                database_status = "UNAVAILABLE"
                database_error = {
                    "type": type(exc).__name__,
                    "message": "Database status could not be retrieved.",
                }

            source_statuses = {
                key: {
                    "data_status": output["data_status"],
                    "source_statuses": output.get("data_provenance", {}),
                }
                for key, output in agent_results.items()
            }
            data_sources = sorted({
                source
                for output in all_results.values()
                for source in output.get("data_sources", [])
            })
            overall_data_status = (
                "SYNTHETIC"
                if any(output["data_status"] == "SYNTHETIC" for output in agent_results.values())
                else "UNAVAILABLE"
                if all(output["data_status"] == "UNAVAILABLE" for output in agent_results.values())
                else next(
                    (
                        output["data_status"]
                        for output in agent_results.values()
                        if output["data_status"] not in {"UNAVAILABLE", "NOT_CONNECTED"}
                    ),
                    "UNAVAILABLE",
                )
            )
            generated_at = utc_now()
            report = {
                "report_id": f"city-intelligence-{utc_now()}",
                "agent_name": "Central City Intelligence Coordinator",
                "status": "success" if all_successful else "partial",
                "summary": (
                    "Combined city intelligence report generated from validated deterministic analytics."
                    if all_successful
                    else "Partial city intelligence report generated; one or more agents or data sources are incomplete."
                ),
                "affected_zones": [{"zone_name": zone} for zone in priority_zones],
                "key_findings": [
                    finding
                    for output in all_results.values()
                    for finding in output.get("key_findings", [])
                ],
                "recommendations": planning.get("recommendations", []),
                "data_sources": data_sources,
                "data_status": overall_data_status,
                "confidence": (
                    "Deterministic source data only; source quality and statistical validation are limited."
                ),
                "generated_at": generated_at,
                "execution_duration_ms": 0.0,
                "overall_status": overall_status,
                "response_source": "RULE_BASED_FALLBACK",
                "overall_summary": (
                    "Combined city intelligence report generated from validated deterministic analytics."
                    if all_successful
                    else "Partial city intelligence report generated; one or more agents or data sources are incomplete."
                ),
                "traffic_findings": agent_results["traffic"],
                "flood_findings": agent_results["flood"],
                "energy_findings": agent_results["energy"],
                "city_planning_findings": planning,
                "cross_domain_analysis": planning.get("cross_domain_findings", []),
                "priority_zones": priority_zones,
                "coordinated_recommendations": planning.get("recommendations", []),
                "missing_data": sorted(set(missing_data)),
                "limitations": sorted(set(limitations)),
                "missing_data_and_limitations": sorted(set(missing_data + limitations)),
                "agent_execution_status": {
                    key: output["status"] for key, output in all_results.items()
                },
                "execution_status": {
                    "status": overall_status,
                    "required_agent_failures": required_failures,
                    "agents": execution_status,
                },
                "required_agent_failures": required_failures,
                "validation_errors": validation_errors,
                "source_data_status": {
                    key: output["data_status"] for key, output in agent_results.items()
                } | {"database": database_status},
                "data_provenance": {
                    "source_statuses": source_statuses | {"database": database_status},
                },
                "provenance_notes": {
                    "source_observations": "Existing Phase 4–6 deterministic services",
                    "synthetic_data": (
                        "Synthetic labels are retained per source; Phase 4 traffic and Phase 6 energy "
                        "datasets in this workspace are synthetic demonstrations."
                    ),
                    "measurements": "No new measurements were generated.",
                    "deterministic_calculations": (
                        "All numerical domain findings come from existing Python analytics services."
                    ),
                    "database_error": database_error,
                },
            }
            model_result = refine_report_summary(report)
            report["response_source"] = model_result["response_source"]
            report["ai_model"] = {
                "status": model_result["model_status"],
                "model": model_result["model"],
                "message": model_result.get("message"),
            }
            if model_result.get("summary"):
                report["ai_explanation"] = model_result["summary"]
            report["execution_duration_ms"] = round(
                (time.perf_counter() - started) * 1000, 2
            )
            report["generated_at"] = utc_now()
            report["agent_execution_status"]["coordinator"] = report["status"]
            report["execution_status"]["agents"]["coordinator"] = {
                "status": report["status"],
                "execution_duration_ms": report["execution_duration_ms"],
                "error": None,
            }
            report["execution_status"]["status"] = report["overall_status"]
            report_valid, report_errors = validate_agent_output(report)
            if not report_valid:
                report["overall_status"] = "partial"
                report["status"] = "partial"
                report["overall_summary"] = "Partial report retained because coordinator output validation found errors."
                report["summary"] = report["overall_summary"]
                report["validation_errors"]["coordinator"] = report_errors
                report["required_agent_failures"].append("coordinator")
                report["execution_status"]["required_agent_failures"] = report["required_agent_failures"]
                report["execution_status"]["status"] = "partial"
                report["agent_execution_status"]["coordinator"] = "partial"
                report["execution_status"]["agents"]["coordinator"]["status"] = "partial"
            self.latest_report = report
            return report
        finally:
            self.lock.release()
