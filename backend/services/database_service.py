"""Database persistence service with Supabase REST integration and local JSON fallback."""

from datetime import datetime, timezone
import json
import logging
import os
import time
from typing import Any, Dict, List, Optional

import requests

from backend.models import STATUS_LIVE, STATUS_NOT_CONNECTED, STATUS_SYNTHETIC
from backend.services.data_validation_service import is_duplicate_weather_observation
from config import BASE_DIR, Config

FALLBACK_FILE = os.path.join(BASE_DIR, "backend", "data", "local_fallback_store.json")
_logger = logging.getLogger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _default_fallback_store() -> Dict[str, Any]:
    """Create initial structure for local development fallback storage."""
    return {
        "weather_observations": [],
        "geographic_features": [],
        "collection_logs": [],
        "energy_assessments": [],
        "energy_scenarios": [],
        "demonstration_measurements": [
            {
                "zone_id": "t-nagar",
                "category": "traffic",
                "metric_name": "demo_congestion_index",
                "metric_value": 0.0,
                "unit": "placeholder",
                "is_synthetic": True,
                "created_at": _utc_now(),
            },
            {
                "zone_id": "velachery",
                "category": "flood",
                "metric_name": "demo_drainage_reference",
                "metric_value": 0.0,
                "unit": "placeholder",
                "is_synthetic": True,
                "created_at": _utc_now(),
            },
        ],
    }


def _load_fallback_store() -> Dict[str, Any]:
    if not os.path.exists(FALLBACK_FILE):
        store = _default_fallback_store()
        _save_fallback_store(store)
        return store
    try:
        with open(FALLBACK_FILE, "r", encoding="utf-8") as fp:
            return json.load(fp)
    except (OSError, json.JSONDecodeError):
        return _default_fallback_store()


def _save_fallback_store(store: Dict[str, Any]) -> None:
    os.makedirs(os.path.dirname(FALLBACK_FILE), exist_ok=True)
    with open(FALLBACK_FILE, "w", encoding="utf-8") as fp:
        json.dump(store, fp, indent=2)


def is_supabase_configured() -> bool:
    """Return True only when both SUPABASE_URL and SUPABASE_KEY are set."""
    return bool(Config.SUPABASE_URL and Config.SUPABASE_KEY)


def _supabase_headers() -> Dict[str, str]:
    return {
        "apikey": Config.SUPABASE_KEY,
        "Authorization": f"Bearer {Config.SUPABASE_KEY}",
        "Content-Type": "application/json",
        "Prefer": "return=representation",
    }


def _supabase_insert(table: str, payload: Any) -> Optional[Any]:
    """Insert record(s) into Supabase via PostgREST."""
    url = f"{Config.SUPABASE_URL.rstrip('/')}/rest/v1/{table}"
    started = time.perf_counter()
    try:
        resp = requests.post(
            url,
            headers=_supabase_headers(),
            json=payload,
            timeout=Config.API_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        _logger.warning("database_write_failed error_type=%s", type(exc).__name__)
        from backend.services.operations_service import record_external_call
        record_external_call(
            "database",
            "UNAVAILABLE",
            (time.perf_counter() - started) * 1000,
        )
        raise
    from backend.services.operations_service import record_external_call
    record_external_call(
        "database",
        "LIVE" if resp.ok else "UNAVAILABLE",
        (time.perf_counter() - started) * 1000,
    )
    resp.raise_for_status()
    return resp.json()


def get_db_status() -> Dict[str, Any]:
    """Report database connection status and active storage mode."""
    if not is_supabase_configured():
        return {
            "provider": "Supabase PostgreSQL",
            "status": STATUS_NOT_CONNECTED,
            "mode": "local_development_fallback",
            "connected": False,
            "message": "SUPABASE_URL or SUPABASE_KEY not configured. Using local JSON fallback.",
        }

    started = time.perf_counter()
    try:
        url = f"{Config.SUPABASE_URL.rstrip('/')}/rest/v1/city_zones?select=zone_id&limit=1"
        resp = requests.get(
            url,
            headers=_supabase_headers(),
            timeout=Config.API_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()
        from backend.services.operations_service import record_external_call
        record_external_call(
            "database",
            "LIVE",
            (time.perf_counter() - started) * 1000,
        )
        return {
            "provider": "Supabase PostgreSQL",
            "status": STATUS_LIVE,
            "mode": "supabase_rest",
            "connected": True,
            "message": "Connected to Supabase PostgreSQL.",
        }
    except requests.RequestException as exc:
        _logger.warning("database_check_failed error_type=%s", type(exc).__name__)
        from backend.services.operations_service import record_external_call
        record_external_call(
            "database",
            "UNAVAILABLE",
            (time.perf_counter() - started) * 1000,
        )
        return {
            "provider": "Supabase PostgreSQL",
            "status": "UNAVAILABLE",
            "mode": "local_development_fallback",
            "connected": False,
            "message": "Supabase connection failed. Using local JSON fallback.",
        }


def save_weather_observation(obs: Dict[str, Any]) -> Dict[str, Any]:
    """Persist a validated weather observation (avoiding duplicates)."""
    store = _load_fallback_store()
    existing = store.get("weather_observations", [])
    if is_duplicate_weather_observation(obs, existing):
        return {"stored": False, "duplicate": True, "storage": "skipped_duplicate"}

    existing.insert(0, obs)
    store["weather_observations"] = existing[:50]
    _save_fallback_store(store)

    if is_supabase_configured():
        try:
            _supabase_insert("weather_observations", {
                "latitude": obs["latitude"],
                "longitude": obs["longitude"],
                "temperature": obs.get("temperature"),
                "humidity": obs.get("humidity"),
                "precipitation": obs.get("precipitation"),
                "wind_speed": obs.get("wind_speed"),
                "observation_time": obs["observation_time"],
                "retrieved_at": obs["retrieved_at"],
                "source": obs["source"],
            })
            return {"stored": True, "duplicate": False, "storage": "supabase_and_local_cache"}
        except requests.RequestException:
            pass

    return {"stored": True, "duplicate": False, "storage": "local_development_fallback"}


def get_latest_weather_observation() -> Optional[Dict[str, Any]]:
    """Return the most recent stored weather observation, if any."""
    store = _load_fallback_store()
    obs_list = store.get("weather_observations", [])
    return obs_list[0] if obs_list else None


def save_geographic_features(features: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Persist validated geographic features to local fallback (and Supabase if configured)."""
    store = _load_fallback_store()
    existing_by_id = {f["feature_id"]: f for f in store.get("geographic_features", []) if "feature_id" in f}
    added = 0
    for feat in features:
        fid = feat.get("feature_id")
        if fid and fid not in existing_by_id:
            added += 1
        if fid:
            existing_by_id[fid] = feat

    store["geographic_features"] = list(existing_by_id.values())[:200]
    _save_fallback_store(store)

    if is_supabase_configured() and features:
        try:
            _supabase_insert("geographic_features", features)
            return {"stored_count": len(features), "new_count": added, "storage": "supabase_and_local_cache"}
        except requests.RequestException:
            pass

    return {"stored_count": len(features), "new_count": added, "storage": "local_development_fallback"}


def get_stored_geographic_features(
    feature_type: Optional[str] = None,
    zone_id: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """Query stored geographic features with optional type and zone filters."""
    store = _load_fallback_store()
    features = store.get("geographic_features", [])
    if feature_type:
        ft = feature_type.strip().lower()
        features = [f for f in features if f.get("feature_type", "").lower() == ft]
    if zone_id:
        zid = zone_id.strip().lower()
        features = [f for f in features if (f.get("zone_id") or "").lower() == zid]
    return features


def log_collection_run(
    source_name: str,
    status: str,
    records_collected: int = 0,
    error_message: Optional[str] = None,
) -> Dict[str, Any]:
    """Record a data collection log entry."""
    entry = {
        "source_name": source_name,
        "status": status,
        "records_collected": records_collected,
        "error_message": error_message,
        "collected_at": _utc_now(),
    }
    store = _load_fallback_store()
    logs = store.get("collection_logs", [])
    logs.insert(0, entry)
    store["collection_logs"] = logs[:100]
    _save_fallback_store(store)

    if is_supabase_configured():
        try:
            _supabase_insert("collection_logs", entry)
        except requests.RequestException:
            pass

    return entry


def get_collection_logs(limit: int = 20) -> List[Dict[str, Any]]:
    """Return recent collection logs."""
    store = _load_fallback_store()
    return store.get("collection_logs", [])[:limit]


def get_demonstration_measurements() -> Dict[str, Any]:
    """Return explicitly labelled synthetic demonstration measurements."""
    store = _load_fallback_store()
    return {
        "status": STATUS_SYNTHETIC,
        "is_synthetic": True,
        "records": store.get("demonstration_measurements", []),
    }
