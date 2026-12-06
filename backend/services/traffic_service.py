"""Traffic observation data management service (Phase 4)."""

import json
import os
from typing import Any, Dict, List, Optional

from backend.models import STATUS_SYNTHETIC, STATUS_UNAVAILABLE
from backend.models.traffic_model import validate_traffic_observation
from config import BASE_DIR

TRAFFIC_DATA_FILE = os.path.join(BASE_DIR, "backend", "data", "traffic_observations.json")


def get_traffic_observations(
    zone_id: Optional[str] = None,
    observations_override: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Load and validate traffic observations, optionally filtered by zone_id."""
    if observations_override is not None:
        raw_records = observations_override
    else:
        if not os.path.exists(TRAFFIC_DATA_FILE):
            return {
                "status": STATUS_UNAVAILABLE,
                "is_synthetic": False,
                "data_source": "None",
                "observations": [],
                "validation_errors": ["Traffic observations dataset not found."],
            }
        with open(TRAFFIC_DATA_FILE, "r", encoding="utf-8") as fp:
            raw_records = json.load(fp)

    valid_records: List[Dict[str, Any]] = []
    validation_errors: List[str] = []

    for rec in raw_records:
        ok, errs = validate_traffic_observation(rec)
        if ok:
            valid_records.append(rec)
        else:
            validation_errors.extend(errs)

    if zone_id:
        zid = zone_id.strip().lower()
        valid_records = [r for r in valid_records if r.get("zone_id", "").lower() == zid]

    if not valid_records:
        return {
            "status": STATUS_UNAVAILABLE,
            "is_synthetic": False,
            "data_source": "None",
            "observations": [],
            "validation_errors": validation_errors,
        }

    is_synth = any(bool(r.get("is_synthetic")) for r in valid_records)
    sources = sorted({r.get("data_source", "Unknown") for r in valid_records})
    return {
        "status": STATUS_SYNTHETIC if is_synth else valid_records[0].get("data_status", STATUS_UNAVAILABLE),
        "is_synthetic": is_synth,
        "data_source": ", ".join(sources),
        "observations": valid_records,
        "validation_errors": validation_errors,
    }
