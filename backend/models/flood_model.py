"""Flood observation and risk assessment models (Phase 5)."""

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from backend.models import (
    STATUS_CACHED,
    STATUS_LIVE,
    STATUS_SYNTHETIC,
    STATUS_UNAVAILABLE,
)
from backend.services.data_validation_service import (
    is_valid_number,
    validate_coordinates,
    validate_iso_timestamp,
)

ALLOWED_FLOOD_STATUSES = {
    STATUS_LIVE,
    STATUS_CACHED,
    STATUS_SYNTHETIC,
    STATUS_UNAVAILABLE,
}


@dataclass
class FloodObservation:
    """Observed or contextual rainfall input (strictly separate from calculated risk)."""

    observation_id: str
    zone_id: str
    latitude: float
    longitude: float
    rainfall_amount: Optional[float]
    rainfall_period: str
    geographic_context: str
    observation_time: str
    data_source: str
    data_status: str
    is_synthetic: bool

    def to_dict(self) -> Dict[str, Any]:
        """Serialize observation to dictionary."""
        return asdict(self)


@dataclass
class FloodRiskAssessment:
    """Calculated flood-risk indicator output (never presented as a physical measurement)."""

    zone_id: str
    zone_name: str
    risk_score: Optional[float]
    risk_category: str
    confidence: str
    excluded_factors: List[str] = field(default_factory=list)
    contributing_factors: List[str] = field(default_factory=list)
    data_status: str = STATUS_UNAVAILABLE
    is_synthetic: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """Serialize assessment to dictionary."""
        return asdict(self)


def validate_flood_observation(obs: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate a flood/rainfall observation record."""
    errors: List[str] = []
    if not isinstance(obs, dict):
        return False, ["Flood observation must be a JSON object."]

    for field_name in ("observation_id", "zone_id", "rainfall_period", "geographic_context", "data_source"):
        val = obs.get(field_name)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"Missing or invalid '{field_name}'.")

    errors.extend(validate_coordinates(obs.get("latitude"), obs.get("longitude")))
    errors.extend(validate_iso_timestamp(obs.get("observation_time"), "observation_time"))

    rain = obs.get("rainfall_amount")
    if rain is not None and (not is_valid_number(rain) or float(rain) < 0.0):
        errors.append("rainfall_amount must be >= 0 mm when provided.")

    status = obs.get("data_status")
    if status not in ALLOWED_FLOOD_STATUSES:
        errors.append(f"Invalid data_status '{status}'.")

    is_synth = obs.get("is_synthetic")
    if not isinstance(is_synth, bool):
        errors.append("is_synthetic must be a boolean.")
    elif is_synth and status == STATUS_LIVE:
        errors.append("Synthetic flood observations cannot be classified as LIVE.")

    return len(errors) == 0, errors
