"""Validation for structured agent and coordinator outputs."""

import json
from datetime import datetime
from math import isfinite
from typing import Any, List, Tuple

from backend.models import (
    STATUS_CACHED,
    STATUS_LIVE,
    STATUS_NOT_CONNECTED,
    STATUS_SYNTHETIC,
    STATUS_UNAVAILABLE,
)

REQUIRED_AGENT_FIELDS = (
    "agent_name",
    "status",
    "summary",
    "affected_zones",
    "key_findings",
    "recommendations",
    "data_sources",
    "data_status",
    "confidence",
    "generated_at",
    "response_source",
    "execution_duration_ms",
)
ALLOWED_DATA_STATUSES = {
    STATUS_LIVE,
    STATUS_CACHED,
    STATUS_SYNTHETIC,
    STATUS_UNAVAILABLE,
    STATUS_NOT_CONNECTED,
}


def _validate_provenance(value: Any, path: str, errors: List[str]) -> None:
    if isinstance(value, dict):
        for key, nested in value.items():
            _validate_provenance(nested, f"{path}.{key}", errors)
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            _validate_provenance(nested, f"{path}[{index}]", errors)
    elif isinstance(value, str) and value not in ALLOWED_DATA_STATUSES:
        errors.append(f"{path} contains an unsupported data status.")


def validate_agent_output(output: Any) -> Tuple[bool, List[str]]:
    """Validate required field types, status values, timestamp and provenance."""
    if not isinstance(output, dict):
        return False, ["Agent output must be a JSON object."]

    errors = [
        f"Missing required field: {field}"
        for field in REQUIRED_AGENT_FIELDS
        if field not in output
    ]
    for field in ("agent_name", "summary", "confidence", "generated_at"):
        if field in output and (
            not isinstance(output[field], str) or not output[field].strip()
        ):
            errors.append(f"{field} must be a non-empty string.")

    if output.get("status") not in {"success", "failed", "partial", "degraded"}:
        errors.append("status must be success, failed, partial, or degraded.")
    if output.get("data_status") not in ALLOWED_DATA_STATUSES:
        errors.append("data_status must be a supported provenance status.")
    if output.get("response_source") not in {"AI_MODEL", "RULE_BASED_FALLBACK"}:
        errors.append("response_source must be AI_MODEL or RULE_BASED_FALLBACK.")

    for field in ("affected_zones", "key_findings", "recommendations", "data_sources"):
        if field in output and not isinstance(output[field], list):
            errors.append(f"{field} must be a list.")
    zones = output.get("affected_zones")
    zones = zones if isinstance(zones, list) else []
    for index, zone in enumerate(zones):
        if not isinstance(zone, dict):
            errors.append(f"affected_zones[{index}] must be an object.")
        elif not isinstance(zone.get("zone_name"), str) or not zone["zone_name"].strip():
            errors.append(f"affected_zones[{index}].zone_name must be a non-empty string.")
    for field in ("key_findings", "data_sources"):
        items = output.get(field)
        items = items if isinstance(items, list) else []
        for index, item in enumerate(items):
            if not isinstance(item, str) or not item.strip():
                errors.append(f"{field}[{index}] must be a non-empty string.")
    recommendations = output.get("recommendations")
    recommendations = recommendations if isinstance(recommendations, list) else []
    for index, item in enumerate(recommendations):
        if not isinstance(item, (str, dict)):
            errors.append(f"recommendations[{index}] must be a string or object.")

    if "generated_at" in output and isinstance(output["generated_at"], str):
        try:
            datetime.fromisoformat(output["generated_at"].replace("Z", "+00:00"))
        except ValueError:
            errors.append("generated_at must be an ISO-8601 timestamp.")

    duration = output.get("execution_duration_ms")
    if isinstance(duration, bool) or not isinstance(duration, (int, float)):
        errors.append("execution_duration_ms must be a non-negative number.")
    elif not isfinite(duration) or duration < 0:
        errors.append("execution_duration_ms must be a finite non-negative number.")

    if output.get("status") == "failed":
        error = output.get("error")
        if not isinstance(error, dict) or not isinstance(error.get("type"), str):
            errors.append("Failed agent outputs must include an error object with a type.")
        elif not isinstance(error.get("message"), str) or not error["message"].strip():
            errors.append("Failed agent error objects must include a message.")

    provenance = output.get("data_provenance")
    if provenance is not None:
        if not isinstance(provenance, dict):
            errors.append("data_provenance must be an object.")
        else:
            _validate_provenance(provenance, "data_provenance", errors)

    try:
        json.dumps(output, allow_nan=False)
    except (TypeError, ValueError):
        errors.append("Agent output must be JSON serializable and contain no non-finite numbers.")

    return not errors, errors
