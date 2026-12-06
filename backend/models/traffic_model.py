"""Traffic observation data model and validation rules (Phase 4)."""

from dataclasses import asdict, dataclass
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

ALLOWED_TRAFFIC_STATUSES = {
    STATUS_LIVE,
    STATUS_CACHED,
    STATUS_SYNTHETIC,
    STATUS_UNAVAILABLE,
}


@dataclass
class TrafficObservation:
    """Normalized traffic observation record."""

    observation_id: str
    zone_id: str
    location_name: str
    latitude: float
    longitude: float
    vehicle_count: int
    average_speed: Optional[float]
    road_capacity: int
    observation_area_km2: float
    observation_time: str
    data_source: str
    data_status: str
    is_synthetic: bool

    def to_dict(self) -> Dict[str, Any]:
        """Serialize dataclass to dictionary."""
        return asdict(self)


def validate_traffic_observation(obs: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate a traffic observation dictionary without fabricating missing values."""
    errors: List[str] = []
    if not isinstance(obs, dict):
        return False, ["Traffic observation must be a JSON object."]

    for field in ("observation_id", "zone_id", "location_name", "data_source"):
        val = obs.get(field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"Missing or invalid '{field}'.")

    errors.extend(validate_coordinates(obs.get("latitude"), obs.get("longitude")))
    errors.extend(validate_iso_timestamp(obs.get("observation_time"), "observation_time"))

    v_count = obs.get("vehicle_count")
    if not is_valid_number(v_count) or int(v_count) < 0:
        errors.append("vehicle_count must be a non-negative number.")

    cap = obs.get("road_capacity")
    if not is_valid_number(cap) or float(cap) <= 0:
        errors.append("road_capacity must be > 0.")

    area = obs.get("observation_area_km2")
    if not is_valid_number(area) or float(area) <= 0:
        errors.append("observation_area_km2 must be > 0.")

    avg_speed = obs.get("average_speed")
    if avg_speed is not None:
        if not is_valid_number(avg_speed) or not (0 <= float(avg_speed) <= 160):
            errors.append("average_speed must be between 0 and 160 km/h when provided.")

    status = obs.get("data_status")
    if status not in ALLOWED_TRAFFIC_STATUSES:
        errors.append(f"Invalid data_status '{status}'.")

    is_synth = obs.get("is_synthetic")
    if not isinstance(is_synth, bool):
        errors.append("is_synthetic must be a boolean.")
    elif is_synth and status == STATUS_LIVE:
        errors.append("Synthetic observations cannot be classified as LIVE.")

    return len(errors) == 0, errors
