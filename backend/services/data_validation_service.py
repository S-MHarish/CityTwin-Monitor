"""Validation rules for incoming weather, geographic, and timestamp data."""

from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple


def is_valid_number(value: Any) -> bool:
    """Return True if value is an int or float (excluding bool)."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_coordinates(latitude: Any, longitude: Any) -> List[str]:
    """Validate latitude (-90..90) and longitude (-180..180)."""
    errors: List[str] = []
    if not is_valid_number(latitude):
        errors.append("Invalid or missing latitude (must be numeric).")
    elif not (-90.0 <= float(latitude) <= 90.0):
        errors.append(f"Latitude {latitude} out of range [-90, 90].")

    if not is_valid_number(longitude):
        errors.append("Invalid or missing longitude (must be numeric).")
    elif not (-180.0 <= float(longitude) <= 180.0):
        errors.append(f"Longitude {longitude} out of range [-180, 180].")

    return errors


def validate_iso_timestamp(value: Any, field_name: str = "timestamp") -> List[str]:
    """Validate that a timestamp is a non-empty ISO-8601 string."""
    if not isinstance(value, str) or not value.strip():
        return [f"Missing or non-string {field_name}."]
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return [f"Invalid ISO-8601 format for {field_name}: '{value}'."]
    return []


def validate_weather_observation(obs: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate a normalized weather observation dictionary."""
    errors: List[str] = []
    if not isinstance(obs, dict):
        return False, ["Weather observation must be a JSON object."]

    errors.extend(validate_coordinates(obs.get("latitude"), obs.get("longitude")))

    if not isinstance(obs.get("source"), str) or not obs["source"].strip():
        errors.append("Missing weather source name.")

    errors.extend(validate_iso_timestamp(obs.get("observation_time"), "observation_time"))
    errors.extend(validate_iso_timestamp(obs.get("retrieved_at"), "retrieved_at"))

    temp = obs.get("temperature")
    if temp is None or not is_valid_number(temp):
        errors.append("Missing or non-numeric temperature.")
    elif not (-90.0 <= float(temp) <= 70.0):
        errors.append(f"Temperature {temp} out of realistic range [-90, 70] °C.")

    humidity = obs.get("humidity")
    if humidity is not None:
        if not is_valid_number(humidity) or not (0.0 <= float(humidity) <= 100.0):
            errors.append(f"Humidity {humidity} out of range [0, 100] %.")

    precipitation = obs.get("precipitation")
    if precipitation is not None:
        if not is_valid_number(precipitation) or float(precipitation) < 0.0:
            errors.append(f"Precipitation {precipitation} must be >= 0 mm.")

    wind_speed = obs.get("wind_speed")
    if wind_speed is not None:
        if not is_valid_number(wind_speed) or float(wind_speed) < 0.0:
            errors.append(f"Wind speed {wind_speed} must be >= 0 km/h.")

    return len(errors) == 0, errors


def validate_geographic_feature(feature: Dict[str, Any]) -> Tuple[bool, List[str]]:
    """Validate a normalized geographic feature dictionary."""
    errors: List[str] = []
    if not isinstance(feature, dict):
        return False, ["Geographic feature must be a JSON object."]

    for required_field in ("feature_id", "feature_type", "feature_name", "source"):
        val = feature.get(required_field)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"Missing or invalid '{required_field}'.")

    errors.extend(validate_coordinates(feature.get("latitude"), feature.get("longitude")))
    errors.extend(validate_iso_timestamp(feature.get("retrieved_at"), "retrieved_at"))
    return len(errors) == 0, errors


def is_duplicate_weather_observation(
    candidate: Dict[str, Any],
    existing_records: Iterable[Dict[str, Any]],
) -> bool:
    """Check whether an observation with the same location, time, and source already exists."""
    key = (
        round(float(candidate.get("latitude", 0.0)), 4),
        round(float(candidate.get("longitude", 0.0)), 4),
        str(candidate.get("observation_time", "")),
        str(candidate.get("source", "")),
    )
    for rec in existing_records:
        rec_key = (
            round(float(rec.get("latitude", 0.0)), 4),
            round(float(rec.get("longitude", 0.0)), 4),
            str(rec.get("observation_time", "")),
            str(rec.get("source", "")),
        )
        if key == rec_key:
            return True
    return False
