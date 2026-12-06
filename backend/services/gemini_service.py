"""Optional backend-only Gemini text refinement for validated reports."""

import json
import logging
import re
import time
from typing import Any, Dict

import requests

from config import Config

GEMINI_TIMEOUT_SECONDS = 12
MAX_SUMMARY_LENGTH = 600
DISALLOWED_CLAIMS = (
    "confirmed flood",
    "flooding is confirmed",
    "confirmed flooding",
    "flooding confirmed",
    "flood has occurred",
    "a flood occurred",
    "flooding occurred",
    "is flooding",
    "will flood",
    "caused by",
    "causes",
    "resulted in",
)
_logger = logging.getLogger(__name__)


def _fallback(model_status: str, message: str) -> Dict[str, Any]:
    if model_status != "NOT_CONFIGURED":
        _logger.warning("gemini_fallback_selected status=%s", model_status)
    return {
        "response_source": "RULE_BASED_FALLBACK",
        "model_status": model_status,
        "model": Config.GEMINI_MODEL,
        "message": message,
    }


def _validated_summary(summary: Any, source: str) -> bool:
    if not isinstance(summary, str) or not summary.strip() or len(summary) > MAX_SUMMARY_LENGTH:
        return False
    source_numbers = set(re.findall(r"\b\d+(?:[.,]\d+)*\b", source))
    summary_numbers = set(re.findall(r"\b\d+(?:[.,]\d+)*\b", summary))
    if not summary_numbers.issubset(source_numbers):
        return False
    lowered = summary.casefold()
    return not any(claim in lowered for claim in DISALLOWED_CLAIMS)


def refine_report_summary(report: Dict[str, Any]) -> Dict[str, Any]:
    """Request a brief explanation; keep deterministic report facts as authoritative."""
    if not Config.GEMINI_API_KEY:
        return _fallback("NOT_CONFIGURED", "GEMINI_API_KEY is not configured.")

    facts = {
        "overall_summary": report.get("overall_summary"),
        "traffic_findings": report.get("traffic_findings", {}).get("key_findings", []),
        "flood_findings": report.get("flood_findings", {}).get("key_findings", []),
        "energy_findings": report.get("energy_findings", {}).get("key_findings", []),
        "cross_domain_analysis": report.get("cross_domain_analysis", []),
        "priority_zones": report.get("priority_zones", []),
        "missing_data": report.get("missing_data", []),
        "limitations": report.get("limitations", []),
    }
    source_json = json.dumps(facts, ensure_ascii=False, allow_nan=False)
    prompt = (
        "Summarize only the validated facts in the JSON supplied. Do not add any measurements, "
        "zones, events, causal claims, predictions, or unsupported conclusions. Flood indicators "
        "are not confirmed floods. Return only a JSON object with exactly one key: summary.\n"
        + source_json
    )
    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{Config.GEMINI_MODEL}:generateContent"
    )
    started = time.perf_counter()
    try:
        response = requests.post(
            url,
            params={"key": Config.GEMINI_API_KEY},
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=GEMINI_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        from backend.services.operations_service import record_external_call
        record_external_call(
            "gemini",
            "LIVE",
            (time.perf_counter() - started) * 1000,
        )
        payload = response.json()
    except ValueError:
        return _fallback("MALFORMED_OUTPUT", "Gemini returned malformed JSON.")
    except requests.RequestException as exc:
        _logger.warning("external_request_failed component=gemini error_type=%s", type(exc).__name__)
        from backend.services.operations_service import record_external_call
        record_external_call(
            "gemini",
            "UNAVAILABLE",
            (time.perf_counter() - started) * 1000,
        )
        return _fallback(
            "UNAVAILABLE",
            f"Gemini unavailable; deterministic fallback retained ({type(exc).__name__}).",
        )
    except (TypeError, KeyError, IndexError):
        return _fallback("MALFORMED_OUTPUT", "Gemini returned an unexpected response structure.")

    try:
        text = payload["candidates"][0]["content"]["parts"][0]["text"].strip()
        parsed = json.loads(text)
        if not isinstance(parsed, dict) or set(parsed) != {"summary"}:
            return _fallback("MALFORMED_OUTPUT", "Gemini returned an unexpected response structure.")
        summary = parsed["summary"]
        if not _validated_summary(summary, source_json):
            return _fallback("INVALID_OUTPUT", "Gemini summary failed factual-output validation.")
        return {
            "response_source": "AI_MODEL",
            "model_status": "AVAILABLE",
            "model": Config.GEMINI_MODEL,
            "summary": summary.strip(),
        }
    except json.JSONDecodeError:
        return _fallback("MALFORMED_OUTPUT", "Gemini returned malformed JSON.")
    except (TypeError, KeyError, IndexError, AttributeError):
        return _fallback(
            "MALFORMED_OUTPUT",
            "Gemini returned an unexpected response structure.",
        )
