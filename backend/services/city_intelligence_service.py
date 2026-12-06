"""City intelligence orchestration service and in-memory report storage."""

from backend.agents.city_coordinator import CityIntelligenceCoordinator

coordinator = CityIntelligenceCoordinator()


def run_city_intelligence():
    return coordinator.run()


def get_latest_report():
    return coordinator.latest_report
