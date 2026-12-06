"""Base utilities for structured domain agents."""

from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def base_output(
    agent_name: str,
    status: str,
    summary: str,
    affected_zones: List[Dict[str, Any]],
    key_findings: List[str],
    recommendations: List[str],
    data_sources: Iterable[str],
    data_status: str,
    confidence: str,
    response_source: str = "RULE_BASED_FALLBACK",
    execution_duration_ms: float = 0.0,
    error: Optional[Dict[str, str]] = None,
    data_provenance: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    output = {
        "agent_name": agent_name,
        "status": status,
        "summary": summary,
        "affected_zones": affected_zones,
        "key_findings": key_findings,
        "recommendations": recommendations,
        "data_sources": sorted(set(data_sources)),
        "data_status": data_status,
        "confidence": confidence,
        "response_source": response_source,
        "execution_duration_ms": round(max(0.0, execution_duration_ms), 2),
        "generated_at": utc_now(),
    }
    if error is not None:
        output["error"] = error
    if data_provenance is not None:
        output["data_provenance"] = data_provenance
    return output
