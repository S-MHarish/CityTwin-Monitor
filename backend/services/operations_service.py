"""Bounded in-process operational measurements and safe dependency diagnostics."""

from collections import Counter, deque
from datetime import datetime, timezone
import threading
import time
from typing import Any, Deque, Dict, List, Optional

from backend.services.database_service import get_db_status
from backend.services.geographic_service import get_geographic_features
from backend.services.weather_service import get_current_weather
from config import Config

_lock = threading.RLock()
_request_samples: Deque[Dict[str, Any]] = deque(maxlen=500)
_external_samples: Deque[Dict[str, Any]] = deque(maxlen=200)
_error_samples: Deque[Dict[str, Any]] = deque(maxlen=20)
_request_counts: Counter = Counter()
_simulation_failures = 0
_agent_failures = 0
_diagnostics_cache: Optional[Dict[str, Any]] = None
_diagnostics_checked_at = 0.0
_LATENCY_WARNING_MS = 1500.0


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def record_request(method: str, path: str, status_code: int, duration_ms: float) -> None:
    """Keep bounded API measurements without request parameters or user content."""
    with _lock:
        _request_samples.append({
            "method": method,
            "path": path,
            "status_code": int(status_code),
            "duration_ms": round(max(0.0, duration_ms), 2),
        })
        _request_counts[str(status_code // 100) + "xx"] += 1


def record_error(component: str, status_code: int, method: str, path: str) -> None:
    """Keep minimal, safe error metadata for the operations dashboard."""
    with _lock:
        _error_samples.append({
            "component": component,
            "status_code": int(status_code),
            "method": method,
            "path": path,
            "checked_at": utc_now(),
        })


def record_external_call(
    component: str,
    status: str,
    duration_ms: float,
    *,
    request_count: int = 1,
) -> None:
    with _lock:
        _external_samples.append({
            "component": component,
            "status": status,
            "duration_ms": round(max(0.0, duration_ms), 2),
            "request_count": max(0, int(request_count)),
            "checked_at": utc_now(),
        })


def record_agent_failure() -> None:
    global _agent_failures
    with _lock:
        _agent_failures += 1


def record_simulation_failure() -> None:
    global _simulation_failures
    with _lock:
        _simulation_failures += 1


def get_performance_snapshot() -> Dict[str, Any]:
    with _lock:
        samples = list(_request_samples)
        external = list(_external_samples)
        counts = dict(_request_counts)
    if samples:
        values = sorted(sample["duration_ms"] for sample in samples)
        average = round(sum(values) / len(values), 2)
        p95 = values[max(0, int((len(values) - 1) * 0.95))]
    else:
        average = None
        p95 = None
    return {
        "request_count_window": len(samples),
        "request_status_counts_window": counts,
        "average_response_ms_window": average,
        "p95_response_ms_window": p95,
        "latency_status": (
            "NOT_AVAILABLE"
            if p95 is None
            else "WARNING"
            if p95 > _LATENCY_WARNING_MS
            else "OK"
        ),
        "latency_warning_threshold_ms": _LATENCY_WARNING_MS,
        "external_call_count_window": sum(item["request_count"] for item in external),
        "external_calls": external[-10:],
    }


def get_recent_errors() -> List[Dict[str, Any]]:
    with _lock:
        return list(_error_samples)


def _diagnostic(
    component: str,
    status: str,
    message: str,
    severity: str,
    remediation: str,
) -> Dict[str, str]:
    return {
        "component": component,
        "status": status,
        "message": message,
        "severity": severity,
        "checked_at": utc_now(),
        "suggested_remediation": remediation,
    }


def _collect_diagnostics() -> Dict[str, Any]:
    diagnostics = []
    checked_at = utc_now()

    try:
        database = get_db_status()
        db_status = database.get("status", "UNAVAILABLE")
    except Exception as exc:
        db_status = "UNAVAILABLE"
        diagnostics.append(_diagnostic(
            "database",
            db_status,
            f"Database status check failed ({type(exc).__name__}).",
            "warning",
            "Check database configuration and network access; local fallback remains available.",
        ))
    else:
        diagnostics.append(_diagnostic(
            "database",
            db_status,
            "Database is connected." if db_status == "LIVE" else
            "Database is not configured; local JSON fallback is active." if db_status == "NOT_CONNECTED" else
            "Database is unavailable; local fallback may be active.",
            "info" if db_status == "LIVE" else "warning",
            "Configure valid Supabase settings if remote persistence is required."
            if db_status != "LIVE" else "No action required.",
        ))

    try:
        weather = get_current_weather(force_refresh=False)
        weather_status = weather.get("status", "UNAVAILABLE")
    except Exception as exc:
        weather_status = "UNAVAILABLE"
        diagnostics.append(_diagnostic(
            "weather_api",
            weather_status,
            f"Weather source check failed ({type(exc).__name__}).",
            "warning",
            "Check Open-Meteo reachability and configured timeout; cached data may be used.",
        ))
    else:
        diagnostics.append(_diagnostic(
            "weather_api",
            weather_status,
            "Weather source is available." if weather_status in {"LIVE", "CACHED"} else
            "Weather source is unavailable.",
            "info" if weather_status in {"LIVE", "CACHED"} else "warning",
            "Check Open-Meteo reachability and configured timeout; cached data may be used."
            if weather_status == "UNAVAILABLE" else "No action required.",
        ))

    try:
        geography = get_geographic_features(force_refresh=False)
        geo_status = geography.get("status", "UNAVAILABLE")
        feature_count = geography.get("count", 0)
    except Exception as exc:
        geo_status = "UNAVAILABLE"
        feature_count = 0
        diagnostics.append(_diagnostic(
            "geographic_api",
            geo_status,
            f"Geographic source check failed ({type(exc).__name__}).",
            "warning",
            "Check Overpass reachability and configured timeout; verify cached GIS coverage.",
        ))
    else:
        diagnostics.append(_diagnostic(
            "geographic_api",
            geo_status,
            f"Geographic source status is {geo_status}; {feature_count} feature(s) are available.",
            "info" if geo_status in {"LIVE", "CACHED"} else "warning",
            "Check Overpass reachability and cached GIS coverage if live features are required."
            if geo_status == "UNAVAILABLE" else "No action required.",
        ))

    if Config.GEMINI_API_KEY:
        diagnostics.append(_diagnostic(
            "gemini",
            "CONFIGURED_UNCHECKED",
            "Gemini credentials are configured; no network probe was sent by operations checks.",
            "info",
            "Run an analysis to observe provider availability; deterministic fallback remains enabled.",
        ))
    else:
        diagnostics.append(_diagnostic(
            "gemini",
            "NOT_CONFIGURED",
            "Gemini is not configured; RULE_BASED_FALLBACK remains active.",
            "warning",
            "Set GEMINI_API_KEY in the backend secret store only if Gemini is required.",
        ))

    try:
        from backend.services.city_intelligence_service import get_latest_report
        latest_report = get_latest_report()
    except Exception as exc:
        agent_status = "UNAVAILABLE"
        agent_message = f"Latest agent report check failed ({type(exc).__name__})."
        agent_severity = "warning"
    else:
        if latest_report is None:
            agent_status = "AVAILABLE"
            agent_message = "Agent registry is loaded; no execution has been recorded in this process."
            agent_severity = "info"
        else:
            failed_agents = latest_report.get("required_agent_failures", [])
            agent_status = "DEGRADED" if failed_agents else "AVAILABLE"
            agent_message = (
                "Latest agent execution reported failures."
                if failed_agents else "Latest agent execution completed without required-agent failures."
            )
            agent_severity = "warning" if failed_agents else "info"
    diagnostics.append(_diagnostic(
        "multi_agent_system",
        agent_status,
        agent_message,
        agent_severity,
        "Inspect the latest report and source diagnostics; retry only after resolving failed dependencies."
        if agent_status == "DEGRADED" else "No action required.",
    ))

    with _lock:
        simulation_failures = _simulation_failures
        agent_failures = _agent_failures
    diagnostics.append(_diagnostic(
        "simulation_system",
        "DEGRADED" if simulation_failures else "AVAILABLE",
        "A simulation failure was recorded in this process."
        if simulation_failures else "Traffic, flood, and energy simulation handlers are registered.",
        "warning" if simulation_failures else "info",
        "Review the latest simulation error and validate input/source data."
        if simulation_failures else "No action required.",
    ))
    performance = get_performance_snapshot()
    if performance["latency_status"] == "WARNING":
        diagnostics.append(_diagnostic(
            "api_latency",
            "WARNING",
            "Measured rolling API p95 exceeds the configured diagnostic threshold.",
            "warning",
            "Inspect slow route timings and external dependency latency before scaling.",
        ))
    elif performance["latency_status"] == "NOT_AVAILABLE":
        diagnostics.append(_diagnostic(
            "api_latency",
            "NOT_AVAILABLE",
            "No API latency sample is available yet.",
            "info",
            "Make requests to collect in-process response timing samples.",
        ))

    overall = "degraded" if any(
        item["severity"] == "warning" for item in diagnostics
    ) else "healthy"
    return {
        "status": overall,
        "checked_at": checked_at,
        "application": {
            "name": Config.APP_NAME,
            "version": Config.APP_VERSION,
            "environment": Config.ENV,
            "status": "RUNNING",
        },
        "database_status": db_status,
        "gemini_status": next(
            item["status"] for item in diagnostics if item["component"] == "gemini"
        ),
        "external_data_status": {
            "weather": weather_status,
            "geographic": geo_status,
        },
        "agent_system_status": agent_status,
        "agent_failure_count_process": agent_failures,
        "simulation_system_status": (
            "DEGRADED" if simulation_failures else "AVAILABLE"
        ),
        "simulation_failure_count_process": simulation_failures,
        "performance": performance,
        "recent_errors": get_recent_errors(),
        "diagnostics": diagnostics,
    }


def get_operational_status(force_refresh: bool = False) -> Dict[str, Any]:
    """Return bounded-cached component diagnostics and process measurements."""
    global _diagnostics_cache, _diagnostics_checked_at
    now = time.monotonic()
    with _lock:
        if (
            not force_refresh
            and _diagnostics_cache is not None
            and now - _diagnostics_checked_at < Config.OPERATIONS_CACHE_TTL_SECONDS
        ):
            cached = dict(_diagnostics_cache)
            cached["performance"] = get_performance_snapshot()
            cached["recent_errors"] = get_recent_errors()
            return cached
        diagnostics = _collect_diagnostics()
        _diagnostics_cache = diagnostics
        _diagnostics_checked_at = time.monotonic()
        return diagnostics


def get_readiness_status() -> Dict[str, Any]:
    """Check local startup essentials; optional integrations may be degraded."""
    import os

    frontend_entry = os.path.join(Config.FRONTEND_DIR, "index.html")
    frontend_available = os.path.isfile(frontend_entry)
    status = get_operational_status()
    essentials = {
        "application_process": True,
        "frontend_entrypoint": frontend_available,
        "agent_registry": True,
        "simulation_handlers": True,
    }
    ready = all(essentials.values())
    return {
        "status": "ready" if ready else "not_ready",
        "ready": ready,
        "checked_at": utc_now(),
        "essentials": essentials,
        "dependencies": {
            "database": status["database_status"],
            "gemini": status["gemini_status"],
            "weather": status["external_data_status"]["weather"],
            "geographic": status["external_data_status"]["geographic"],
        },
    }
