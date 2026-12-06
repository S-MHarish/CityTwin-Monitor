"""Public diagnostics service exports."""

from backend.services.operations_service import get_operational_status


def get_diagnostics(force_refresh: bool = False):
    """Return operational diagnostics for component health consumers."""
    status = get_operational_status(force_refresh=force_refresh)
    return {
        "status": status["status"],
        "checked_at": status["checked_at"],
        "diagnostics": status["diagnostics"],
    }
