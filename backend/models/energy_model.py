"""Validation model for synthetic energy observations."""

from typing import Any, Dict, Tuple


def validate_energy_observation(record: Dict[str, Any]) -> Tuple[bool, list]:
    errors = []
    required_strings = (
        "observation_id",
        "zone_id",
        "zone_name",
        "observation_time",
        "data_source",
        "data_status",
    )
    for field in required_strings:
        if not isinstance(record.get(field), str) or not record[field].strip():
            errors.append(f"{field} is required.")

    for field in (
        "latitude",
        "longitude",
        "energy_consumption_kwh",
        "peak_demand_kw",
        "renewable_energy_kwh",
    ):
        value = record.get(field)
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            errors.append(f"{field} must be numeric.")

    for field in (
        "energy_consumption_kwh",
        "peak_demand_kw",
        "renewable_energy_kwh",
    ):
        value = record.get(field)
        if isinstance(value, (int, float)) and value < 0:
            errors.append(f"{field} must be non-negative.")

    renewable = record.get("renewable_energy_kwh")
    consumption = record.get("energy_consumption_kwh")
    if (
        isinstance(renewable, (int, float))
        and isinstance(consumption, (int, float))
        and renewable > consumption
    ):
        errors.append("renewable_energy_kwh cannot exceed energy_consumption_kwh.")

    if not isinstance(record.get("is_synthetic"), bool):
        errors.append("is_synthetic must be boolean.")

    emissions = record.get("estimated_carbon_emissions_kg")
    if emissions is not None and (
        not isinstance(emissions, (int, float)) or isinstance(emissions, bool) or emissions < 0
    ):
        errors.append("estimated_carbon_emissions_kg must be a non-negative number.")

    return len(errors) == 0, errors
