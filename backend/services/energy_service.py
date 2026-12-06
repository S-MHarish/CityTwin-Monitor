"""Energy observation loading and local persistence service."""

import json
import os
from typing import Any, Dict, List, Optional

from backend.models import STATUS_SYNTHETIC, STATUS_UNAVAILABLE
from backend.models.energy_model import validate_energy_observation
from backend.services.database_service import get_db_status, _load_fallback_store, _save_fallback_store
from config import BASE_DIR

ENERGY_DATA_FILE = os.path.join(BASE_DIR, "backend", "data", "energy_observations.json")


def get_energy_observations(
    zone_id: Optional[str] = None,
    observations_override: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    if observations_override is not None:
        records = observations_override
    else:
        if not os.path.exists(ENERGY_DATA_FILE):
            return {
                "status": STATUS_UNAVAILABLE,
                "is_synthetic": False,
                "data_source": "None",
                "observations": [],
                "validation_errors": ["Energy observations dataset not found."],
            }
        with open(ENERGY_DATA_FILE, "r", encoding="utf-8") as fp:
            records = json.load(fp)

    valid = []
    errors = []
    for record in records:
        ok, errs = validate_energy_observation(record)
        if ok:
            valid.append(record)
        else:
            errors.extend(errs)

    if zone_id:
        zone_id = zone_id.strip().lower()
        valid = [r for r in valid if r["zone_id"].lower() == zone_id]

    if not valid:
        return {
            "status": STATUS_UNAVAILABLE if not errors else STATUS_SYNTHETIC,
            "is_synthetic": bool(valid and any(r["is_synthetic"] for r in valid)),
            "data_source": "None",
            "observations": [],
            "validation_errors": errors,
        }

    synthetic = any(bool(r["is_synthetic"]) for r in valid)
    sources = sorted({r["data_source"] for r in valid})
    return {
        "status": STATUS_SYNTHETIC if synthetic else valid[0]["data_status"],
        "is_synthetic": synthetic,
        "data_source": ", ".join(sources),
        "observations": valid,
        "validation_errors": errors,
    }


def save_energy_assessment(assessment: Dict[str, Any]) -> Dict[str, Any]:
    """Cache an assessment in the existing local fallback JSON store."""
    store = _load_fallback_store()
    assessments = store.setdefault("energy_assessments", [])
    assessments.insert(0, assessment)
    store["energy_assessments"] = assessments[:100]
    _save_fallback_store(store)
    return {"stored": True, "storage": "local_development_fallback", "database": get_db_status()}


def save_energy_scenario(scenario: Dict[str, Any]) -> Dict[str, Any]:
    """Cache a hypothetical scenario in the existing local fallback JSON store."""
    store = _load_fallback_store()
    scenarios = store.setdefault("energy_scenarios", [])
    scenarios.insert(0, scenario)
    store["energy_scenarios"] = scenarios[:100]
    _save_fallback_store(store)
    return {"stored": True, "storage": "local_development_fallback", "database": get_db_status()}
