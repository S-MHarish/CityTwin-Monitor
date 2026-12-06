"""Geospatial and city metadata service for Phase 2 (Chennai demo)."""

import json
import os
from typing import Any, Dict, List, Optional

from config import BASE_DIR

DATA_DIR = os.path.join(BASE_DIR, "backend", "data")
ZONES_FILE = os.path.join(DATA_DIR, "city_zones.json")
MARKERS_FILE = os.path.join(DATA_DIR, "city_markers.json")

VALID_MARKER_CATEGORIES = {"traffic", "flood", "energy", "general"}

CITY_CONFIG: Dict[str, Any] = {
    "city_name": "Chennai",
    "state": "Tamil Nadu",
    "country": "India",
    "center_latitude": 13.0827,
    "center_longitude": 80.2707,
    "default_zoom": 12,
}


def _load_json_file(file_path: str) -> List[Dict[str, Any]]:
    """Load and parse a JSON array file from disk."""
    with open(file_path, "r", encoding="utf-8") as fp:
        return json.load(fp)


def get_all_zones() -> List[Dict[str, Any]]:
    """Return all demonstration city zones."""
    return _load_json_file(ZONES_FILE)


def get_zone_by_id(zone_id: str) -> Optional[Dict[str, Any]]:
    """Return a single demonstration zone matching zone_id, or None."""
    normalized = zone_id.strip().lower()
    for zone in get_all_zones():
        if zone.get("zone_id", "").lower() == normalized:
            return zone
    return None


def get_markers(category: Optional[str] = None) -> List[Dict[str, Any]]:
    """Return demonstration map markers, optionally filtered by category."""
    markers = _load_json_file(MARKERS_FILE)
    if category is None or category.strip() == "":
        return markers

    normalized = category.strip().lower()
    if normalized not in VALID_MARKER_CATEGORIES:
        raise ValueError(
            f"Invalid marker category '{category}'. Allowed values: {', '.join(sorted(VALID_MARKER_CATEGORIES))}."
        )
    return [m for m in markers if m.get("category", "").lower() == normalized]


def get_city_overview() -> Dict[str, Any]:
    """Return city center coordinates, zoom defaults, and zone/marker counts."""
    zones = get_all_zones()
    markers = get_markers()
    return {
        **CITY_CONFIG,
        "available_zones_count": len(zones),
        "available_markers_count": len(markers),
    }


def get_city_metadata() -> Dict[str, Any]:
    """Return map provider, data transparency, and limitation disclosures."""
    return {
        "map_provider": "OpenStreetMap",
        "map_attribution": "© OpenStreetMap contributors",
        "satellite_layer_status": "unavailable_no_permitted_provider_configured",
        "geographic_data_type": "Approximate Demonstration GeoJSON Polygons & Synthetic Point Markers",
        "city": f"{CITY_CONFIG['city_name']}, {CITY_CONFIG['state']}, {CITY_CONFIG['country']}",
        "data_limitations": [
            "Zone boundaries are approximate demonstration polygons, not official municipal boundaries.",
            "Map markers represent synthetic demonstration locations, not verified live IoT sensors.",
            "No live traffic, flood, or energy telemetry is connected in Phase 2.",
        ],
        "demonstration_data_disclosure": (
            "OpenStreetMap provides the base geographic map tiles. "
            "All city zones and markers displayed in Phase 2 are demonstration data only."
        ),
    }
