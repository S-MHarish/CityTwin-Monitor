"""Open-Meteo weather and rainfall data integration for Chennai."""

from datetime import datetime, timezone
import logging
import time
from typing import Any, Dict, Optional

import requests

from backend.models import STATUS_CACHED, STATUS_LIVE, STATUS_UNAVAILABLE
from backend.services.city_service import CITY_CONFIG
from backend.services.data_validation_service import validate_weather_observation
from backend.services.database_service import (
    get_latest_weather_observation,
    save_weather_observation,
)
from config import Config

WMO_WEATHER_CODES: Dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    95: "Thunderstorm",
}

_weather_cache: Dict[str, Any] = {
    "current": None,
    "forecast": None,
    "fetched_at_epoch": 0.0,
    "last_error": None,
}
_logger = logging.getLogger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_cache_valid() -> bool:
    if _weather_cache["current"] is None:
        return False
    age = time.time() - _weather_cache["fetched_at_epoch"]
    return age < Config.CACHE_TTL_SECONDS


def _fetch_open_meteo() -> Dict[str, Any]:
    params = {
        "latitude": CITY_CONFIG["center_latitude"],
        "longitude": CITY_CONFIG["center_longitude"],
        "current": "temperature_2m,relative_humidity_2m,precipitation,rain,wind_speed_10m,weather_code",
        "hourly": "temperature_2m,precipitation_probability,precipitation,rain",
        "forecast_days": 1,
        "timezone": "auto",
    }
    started = time.perf_counter()
    try:
        resp = requests.get(
            Config.OPEN_METEO_BASE_URL,
            params=params,
            timeout=Config.API_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        _logger.warning("external_request_failed component=weather error_type=%s", type(exc).__name__)
        from backend.services.operations_service import record_external_call
        record_external_call(
            "weather_api",
            "UNAVAILABLE",
            (time.perf_counter() - started) * 1000,
        )
        raise
    from backend.services.operations_service import record_external_call
    record_external_call(
        "weather_api",
        "LIVE" if resp.ok else "UNAVAILABLE",
        (time.perf_counter() - started) * 1000,
    )
    resp.raise_for_status()
    payload = resp.json()
    if not isinstance(payload, dict) or "current" not in payload:
        raise ValueError("Invalid response structure from Open-Meteo API.")
    return payload


def _normalize_current(payload: Dict[str, Any], retrieved_at: str) -> Dict[str, Any]:
    current = payload.get("current", {})
    code = current.get("weather_code")
    return {
        "city": CITY_CONFIG["city_name"],
        "latitude": payload.get("latitude", CITY_CONFIG["center_latitude"]),
        "longitude": payload.get("longitude", CITY_CONFIG["center_longitude"]),
        "temperature": current.get("temperature_2m"),
        "humidity": current.get("relative_humidity_2m"),
        "precipitation": current.get("precipitation"),
        "rainfall": current.get("rain"),
        "wind_speed": current.get("wind_speed_10m"),
        "weather_code": code,
        "weather_condition": WMO_WEATHER_CODES.get(code, "Unknown") if code is not None else "Unavailable",
        "observation_time": current.get("time"),
        "retrieved_at": retrieved_at,
        "source": "Open-Meteo API",
        "units": {
            "temperature": "°C",
            "humidity": "%",
            "precipitation": "mm",
            "rainfall": "mm",
            "wind_speed": "km/h",
        },
    }


def _normalize_forecast(payload: Dict[str, Any], retrieved_at: str) -> Dict[str, Any]:
    hourly = payload.get("hourly", {})
    times = hourly.get("time", [])[:12]
    temps = hourly.get("temperature_2m", [])[:12]
    probs = hourly.get("precipitation_probability", [])[:12]
    precip = hourly.get("precipitation", [])[:12]
    rain = hourly.get("rain", [])[:12]

    entries = []
    for i, ts in enumerate(times):
        entries.append({
            "time": ts,
            "temperature": temps[i] if i < len(temps) else None,
            "precipitation_probability": probs[i] if i < len(probs) else None,
            "precipitation": precip[i] if i < len(precip) else None,
            "rain": rain[i] if i < len(rain) else None,
        })

    return {
        "city": CITY_CONFIG["city_name"],
        "latitude": payload.get("latitude", CITY_CONFIG["center_latitude"]),
        "longitude": payload.get("longitude", CITY_CONFIG["center_longitude"]),
        "retrieved_at": retrieved_at,
        "source": "Open-Meteo API",
        "hourly_forecast": entries,
    }


def get_current_weather(force_refresh: bool = False) -> Dict[str, Any]:
    """Return current weather for Chennai with caching, validation, and safe fallback."""
    if not force_refresh and _is_cache_valid():
        return {
            "status": STATUS_CACHED,
            "source": "Open-Meteo API",
            "observation": _weather_cache["current"],
            "validation_errors": [],
            "error": _weather_cache["last_error"],
        }

    retrieved_at = _utc_now()
    try:
        raw = _fetch_open_meteo()
        normalized_current = _normalize_current(raw, retrieved_at)
        is_valid, errors = validate_weather_observation(normalized_current)
        if not is_valid:
            raise ValueError("Weather data validation failed: " + "; ".join(errors))

        normalized_forecast = _normalize_forecast(raw, retrieved_at)

        _weather_cache["current"] = normalized_current
        _weather_cache["forecast"] = normalized_forecast
        _weather_cache["fetched_at_epoch"] = time.time()
        _weather_cache["last_error"] = None

        save_weather_observation(normalized_current)

        return {
            "status": STATUS_LIVE,
            "source": "Open-Meteo API",
            "observation": normalized_current,
            "validation_errors": [],
            "error": None,
        }
    except (requests.RequestException, ValueError, TypeError) as exc:
        _logger.warning(
            "weather_source_unavailable error_type=%s",
            type(exc).__name__,
        )
        err_msg = (
            f"Weather provider request failed ({type(exc).__name__})."
            if isinstance(exc, requests.RequestException)
            else f"Weather provider response was invalid ({type(exc).__name__})."
        )
        _weather_cache["last_error"] = err_msg

        # Return preserved in-memory or persisted fallback if available
        cached = _weather_cache["current"] or get_latest_weather_observation()
        if cached is not None:
            return {
                "status": STATUS_CACHED,
                "source": "Open-Meteo API",
                "observation": cached,
                "validation_errors": [],
                "error": f"Live fetch failed ({err_msg}); serving last valid cached observation.",
            }

        return {
            "status": STATUS_UNAVAILABLE,
            "source": "Open-Meteo API",
            "observation": None,
            "validation_errors": [],
            "error": err_msg,
        }


def get_weather_forecast(force_refresh: bool = False) -> Dict[str, Any]:
    """Return hourly weather forecast for Chennai with caching and failure handling."""
    if force_refresh or not _is_cache_valid():
        # Refresh both current and forecast together to avoid duplicate calls
        current_res = get_current_weather(force_refresh=force_refresh)
        if current_res["status"] == STATUS_UNAVAILABLE and _weather_cache["forecast"] is None:
            return {
                "status": STATUS_UNAVAILABLE,
                "source": "Open-Meteo API",
                "forecast": None,
                "error": current_res["error"],
            }

    if _weather_cache["forecast"] is not None:
        status = STATUS_LIVE if _weather_cache["last_error"] is None and force_refresh else STATUS_CACHED
        return {
            "status": status,
            "source": "Open-Meteo API",
            "forecast": _weather_cache["forecast"],
            "error": _weather_cache["last_error"],
        }

    return {
        "status": STATUS_UNAVAILABLE,
        "source": "Open-Meteo API",
        "forecast": None,
        "error": _weather_cache["last_error"] or "No forecast data available.",
    }
