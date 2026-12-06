"""System-level service functions for health, info, and status."""

from datetime import datetime, timezone
import platform
from typing import Any, Dict, List

from config import Config

PHASE_1_MODULES: List[Dict[str, str]] = [
    {"id": "overview", "name": "Overview & Interactive City Map", "status": "active", "phase": "Phase 2"},
    {"id": "data", "name": "Data Intelligence & Ingestion", "status": "active", "phase": "Phase 3"},
    {"id": "traffic", "name": "Traffic Intelligence", "status": "active", "phase": "Phase 4"},
    {"id": "flood", "name": "Flood Risk Intelligence", "status": "active", "phase": "Phase 5"},
    {"id": "energy", "name": "Energy Intelligence", "status": "active", "phase": "Phase 6"},
    {"id": "agents", "name": "Multi-Agent AI Command Center", "status": "active", "phase": "Phase 7"},
    {"id": "planner", "name": "AI City Planner", "status": "planned", "phase": "Future"},
    {"id": "simulator", "name": "Scenario Simulator", "status": "planned", "phase": "Future"},
    {"id": "monitoring", "name": "System Monitoring", "status": "active", "phase": "Phase 1"},
]


def _utc_timestamp() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).isoformat()


def get_health_status() -> Dict[str, Any]:
    """Return application health metadata."""
    return {
        "status": "healthy",
        "application": Config.APP_NAME,
        "version": Config.APP_VERSION,
        "timestamp": _utc_timestamp(),
    }


def get_system_info() -> Dict[str, Any]:
    """Return project metadata, environment, and module registry."""
    return {
        "project_name": Config.APP_NAME,
        "version": Config.APP_VERSION,
        "environment": Config.ENV,
        "phase": "Phase 7 - Multi-Agent AI System",
        "python_version": platform.python_version(),
        "available_modules": PHASE_1_MODULES,
    }


def get_system_status() -> Dict[str, Any]:
    """Return live backend operational status and timestamp."""
    from backend.services.operations_service import get_operational_status

    operational = get_operational_status()
    return {
        "backend_status": "online" if operational["status"] in {"healthy", "degraded"} else "offline",
        "debug_mode": Config.DEBUG,
        "timestamp": operational["checked_at"],
        "services": {
            "api": "operational",
            "database": operational["database_status"],
            "ai_agents": operational["agent_system_status"],
            "geospatial_engine": operational["external_data_status"]["geographic"],
        },
        "operations": operational,
    }
