"""Data status constants and model schemas for Phase 3."""

from dataclasses import asdict, dataclass
from typing import Any, Dict, Optional

# Standardized Data Transparency Statuses
STATUS_LIVE = "LIVE"
STATUS_CACHED = "CACHED"
STATUS_SYNTHETIC = "SYNTHETIC"
STATUS_UNAVAILABLE = "UNAVAILABLE"
STATUS_NOT_CONNECTED = "NOT_CONNECTED"


@dataclass
class WeatherObservation:
    """Normalized weather observation record."""

    latitude: float
    longitude: float
    temperature: Optional[float]
    humidity: Optional[float]
    precipitation: Optional[float]
    wind_speed: Optional[float]
    observation_time: str
    retrieved_at: str
    source: str
    weather_code: Optional[int] = None
    rainfall: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        """Serialize dataclass to dictionary."""
        return asdict(self)


@dataclass
class GeographicFeature:
    """Normalized geographic feature record."""

    feature_id: str
    feature_type: str
    feature_name: str
    latitude: float
    longitude: float
    zone_id: Optional[str]
    source: str
    retrieved_at: str

    def to_dict(self) -> Dict[str, Any]:
        """Serialize dataclass to dictionary."""
        return asdict(self)
