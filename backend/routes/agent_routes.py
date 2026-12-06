"""Phase 7 multi-agent and city intelligence API routes."""

from flask import Blueprint, request

from backend.agents.city_planning_agent import CityPlanningAgent
from backend.agents.energy_agent import EnergyIntelligenceAgent
from backend.agents.flood_agent import FloodIntelligenceAgent
from backend.agents.traffic_agent import TrafficIntelligenceAgent
from backend.agents.base_agent import base_output
from backend.services.agent_validation_service import validate_agent_output
from backend.services.city_intelligence_service import get_latest_report, run_city_intelligence
from backend.utils.response import error_response, success_response
from config import Config

agent_bp = Blueprint("agents", __name__)

AGENT_REGISTRY = [
    {"id": "traffic", "name": "Traffic Intelligence Agent", "domain": "traffic"},
    {"id": "flood", "name": "Flood Intelligence Agent", "domain": "flood"},
    {"id": "energy", "name": "Energy Intelligence Agent", "domain": "energy"},
    {"id": "city-planning", "name": "City Planning Agent", "domain": "planning"},
    {"id": "coordinator", "name": "Central City Intelligence Coordinator", "domain": "coordination"},
]


def _validate_empty_request_body():
    """Accept an empty body or an empty JSON object; reject malformed/unknown inputs."""
    if not request.get_data(cache=True):
        return None
    if not request.is_json:
        return "Request body must be a JSON object."
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return "Request body must be a valid JSON object."
    if body:
        return "This endpoint does not accept request options."
    return None


def _run_individual(agent, label):
    valid, errors = validate_agent_output(agent)
    if not valid:
        return error_response(
            f"{label} returned invalid output.",
            502,
            {"validation_errors": errors, "agent_result": agent},
        )
    status_code = 200 if agent["status"] == "success" else 207
    return success_response(f"{label} executed", agent, status_code)


def _validated_planning_input(agent, label):
    valid, errors = validate_agent_output(agent)
    if valid:
        return agent
    return base_output(
        label,
        "failed",
        "Agent output was excluded because it failed schema validation.",
        [],
        [],
        [],
        [label],
        "UNAVAILABLE",
        "No validated findings available.",
        error={"type": "OutputValidationError", "message": "; ".join(errors)},
    )


@agent_bp.route("/api/agents/status", methods=["GET"])
def agents_status():
    gemini_configured = bool(Config.GEMINI_API_KEY)
    return success_response("Agent system status retrieved", {
        "coordinator": "available",
        "agents": [
            {**agent, "status": "available"}
            for agent in AGENT_REGISTRY
        ],
        "gemini": "CONFIGURED" if gemini_configured else "NOT_CONFIGURED",
        "default_response_source": "AI_MODEL" if gemini_configured else "RULE_BASED_FALLBACK",
    })


@agent_bp.route("/api/agents", methods=["GET"])
def agents_list():
    return success_response("Registered agents retrieved", {"agents": AGENT_REGISTRY})


@agent_bp.route("/api/agents/run", methods=["POST"])
def agents_run():
    body_error = _validate_empty_request_body()
    if body_error:
        return error_response(body_error, 400)
    report = run_city_intelligence()
    if report.get("status") == "in_progress":
        return success_response(report["message"], report, 202)
    status_code = 200 if report["overall_status"] == "successful" else 207
    return success_response("City intelligence agents executed", report, status_code)


@agent_bp.route("/api/agents/results", methods=["GET"])
def agents_results():
    report = get_latest_report()
    if report is None:
        return success_response(
            "No agent execution result exists yet.",
            {"status": "not_run", "report": None},
        )
    return success_response("Latest agent execution results retrieved", report)


@agent_bp.route("/api/agents/traffic", methods=["GET"])
def traffic_agent():
    return _run_individual(TrafficIntelligenceAgent().run(), "Traffic agent")


@agent_bp.route("/api/agents/flood", methods=["GET"])
def flood_agent():
    return _run_individual(FloodIntelligenceAgent().run(), "Flood agent")


@agent_bp.route("/api/agents/energy", methods=["GET"])
def energy_agent():
    return _run_individual(EnergyIntelligenceAgent().run(), "Energy agent")


@agent_bp.route("/api/agents/city-planning", methods=["GET"])
def city_planning_agent():
    traffic = _validated_planning_input(TrafficIntelligenceAgent().run(), "Traffic Intelligence Agent")
    flood = _validated_planning_input(FloodIntelligenceAgent().run(), "Flood Intelligence Agent")
    energy = _validated_planning_input(EnergyIntelligenceAgent().run(), "Energy Intelligence Agent")
    data = CityPlanningAgent().run(traffic, flood, energy)
    return _run_individual(data, "City Planning Agent")


@agent_bp.route("/api/city-intelligence/analyze", methods=["POST"])
def city_intelligence_analyze():
    body_error = _validate_empty_request_body()
    if body_error:
        return error_response(body_error, 400)
    result = run_city_intelligence()
    if result.get("status") == "in_progress":
        return success_response(result["message"], result, 202)
    status_code = 200 if result["overall_status"] == "successful" else 207
    return success_response("City intelligence analysis completed", result, status_code)


@agent_bp.route("/api/city-intelligence/report", methods=["GET"])
def city_intelligence_report():
    report = get_latest_report()
    if report is None:
        return success_response(
            "No city intelligence report exists yet.",
            {"status": "not_run", "report": None},
        )
    return success_response("City intelligence report retrieved", report)
