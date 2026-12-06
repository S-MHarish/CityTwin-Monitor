"""OpenStreetMap / Overpass API geographic feature integration."""

from datetime import datetime, timezone
import logging
import math
import time
from typing import Any, Dict, List, Optional

import requests

from backend.models import STATUS_CACHED, STATUS_LIVE, STATUS_UNAVAILABLE
from backend.services.city_service import CITY_CONFIG, get_all_zones
from backend.services.data_validation_service import validate_geographic_feature
from backend.services.database_service import (
    get_stored_geographic_features,
    save_geographic_features,
)
from config import Config

_geo_cache: Dict[str, Any] = {
    "features": None,
    "fetched_at_epoch": 0.0,
    "last_error": None,
}
_logger = logging.getLogger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_cache_valid() -> bool:
    if _geo_cache["features"] is None:
        return False
    return (time.time() - _geo_cache["fetched_at_epoch"]) < Config.CACHE_TTL_SECONDS


def _nearest_zone_id(lat: float, lon: float, zones: List[Dict[str, Any]]) -> Optional[str]:
    """Find the closest demonstration zone_id using Euclidean approximation."""
    best_id: Optional[str] = None
    best_dist = float("inf")
    for z in zones:
        d = math.hypot(lat - float(z["latitude"]), lon - float(z["longitude"]))
        if d < best_dist:
            best_dist = d
            best_id = z["zone_id"]
    return best_id


def _classify_feature(tags: Dict[str, Any]) -> str:
    if "highway" in tags:
        return "road"
    if "waterway" in tags or tags.get("natural") == "water":
        return "water_body"
    if tags.get("leisure") == "park":
        return "park"
    if "building" in tags:
        return "building"
    return "infrastructure"


def _fetch_overpass_features() -> List[Dict[str, Any]]:
    lat = CITY_CONFIG["center_latitude"]
    lon = CITY_CONFIG["center_longitude"]
    query = (
        f"[out:json][timeout:{Config.API_TIMEOUT_SECONDS}];"
        f"("
        f'way["highway"]["name"](around:1200,{lat},{lon});'
        f'way["natural"="water"]["name"](around:2000,{lat},{lon});'
        f'way["leisure"="park"]["name"](around:2000,{lat},{lon});'
        f");"
        f"out center 20;"
    )
    started = time.perf_counter()
    try:
        resp = requests.post(
            Config.OVERPASS_API_URL,
            data={"data": query},
            headers={"User-Agent": f"CityTwin-AI/{Config.APP_VERSION}"},
            timeout=Config.API_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        _logger.warning(
            "external_request_failed component=geographic error_type=%s",
            type(exc).__name__,
        )
        from backend.services.operations_service import record_external_call
        record_external_call(
            "geographic_api",
            "UNAVAILABLE",
            (time.perf_counter() - started) * 1000,
        )
        raise
    from backend.services.operations_service import record_external_call
    record_external_call(
        "geographic_api",
        "LIVE" if resp.ok else "UNAVAILABLE",
        (time.perf_counter() - started) * 1000,
    )
    if resp.status_code == 429:
        raise requests.RequestException("Overpass API rate limit exceeded (HTTP 429).")
    resp.raise_for_status()
    payload = resp.json()
    elements = payload.get("elements")
    if not isinstance(elements, list):
        raise ValueError("Invalid Overpass API response structure.")
    return elements


def get_geographic_features(
    feature_type: Optional[str] = None,
    zone_id: Optional[str] = None,
    force_refresh: bool = False,
) -> Dict[str, Any]:
    """Return cached or live OpenStreetMap geographic features with optional filters."""
    status = STATUS_CACHED
    error_msg = _geo_cache["last_error"]
    features_list: Optional[List[Dict[str, Any]]] = _geo_cache["features"]
    if features_list is not None and len(features_list) == 0 and error_msg:
        status = STATUS_UNAVAILABLE

    if force_refresh or not _is_cache_valid():
        retrieved_at = _utc_now()
        try:
            elements = _fetch_overpass_features()
            zones = get_all_zones()
            normalized: List[Dict[str, Any]] = []

            for el in elements:
                tags = el.get("tags", {})
                name = tags.get("name")
                center = el.get("center") or {}
                lat = el.get("lat", center.get("lat"))
                lon = el.get("lon", center.get("lon"))
                if not name or lat is None or lon is None:
                    continue

                feat = {
                    "feature_id": f"osm-{el.get('type', 'el')}-{el.get('id')}",
                    "feature_type": _classify_feature(tags),
                    "feature_name": str(name),
                    "latitude": float(lat),
                    "longitude": float(lon),
                    "zone_id": _nearest_zone_id(float(lat), float(lon), zones),
                    "source": "OpenStreetMap / Overpass API",
                    "retrieved_at": retrieved_at,
                }
                is_valid, _ = validate_geographic_feature(feat)
                if is_valid:
                    normalized.append(feat)

            _geo_cache["features"] = normalized
            _geo_cache["fetched_at_epoch"] = time.time()
            _geo_cache["last_error"] = None
            save_geographic_features(normalized)

            features_list = normalized
            status = STATUS_LIVE
            error_msg = None
        except (requests.RequestException, ValueError, TypeError) as exc:
            _logger.warning(
                "geographic_source_unavailable error_type=%s",
                type(exc).__name__,
            )
            error_msg = (
                f"Geographic provider request failed ({type(exc).__name__})."
                if isinstance(exc, requests.RequestException)
                else f"Geographic provider response was invalid ({type(exc).__name__})."
            )
            _geo_cache["last_error"] = error_msg
            fallback = _geo_cache["features"] or get_stored_geographic_features()
            if fallback:
                features_list = fallback
                status = STATUS_CACHED
                _geo_cache["fetched_at_epoch"] = time.time()
                error_msg = f"Overpass fetch failed ({error_msg}); serving cached features."
            else:
                features_list = []
                _geo_cache["features"] = []
                _geo_cache["fetched_at_epoch"] = time.time()
                status = STATUS_UNAVAILABLE

    filtered = features_list or []
    if feature_type:
        ft = feature_type.strip().lower()
        filtered = [f for f in filtered if f.get("feature_type", "").lower() == ft]
    if zone_id:
        zid = zone_id.strip().lower()
        filtered = [f for f in filtered if (f.get("zone_id") or "").lower() == zid]

    return {
        "status": status,
        "source": "OpenStreetMap / Overpass API",
        "attribution": "© OpenStreetMap contributors",
        "count": len(filtered),
        "features": filtered,
        "error": error_msg,
    }
