"""Reproducible, dependency-light HTTP measurements for the local CityTwin app."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import statistics
import time
from typing import Any, Dict, List

import requests


def _request(base_url: str, method: str, path: str, body: Dict[str, Any] = None) -> Dict[str, Any]:
    started = time.perf_counter()
    try:
        response = requests.request(
            method,
            base_url.rstrip("/") + path,
            json=body,
            timeout=60,
            headers={"Accept": "application/json"},
        )
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        return {
            "success": response.status_code < 400,
            "status_code": response.status_code,
            "duration_ms": duration_ms,
            "response_bytes": len(response.content),
        }
    except requests.RequestException as exc:
        return {
            "success": False,
            "status_code": None,
            "duration_ms": round((time.perf_counter() - started) * 1000, 2),
            "response_bytes": None,
            "error_type": type(exc).__name__,
        }


def _summarize(samples: List[Dict[str, Any]]) -> Dict[str, Any]:
    durations = [item["duration_ms"] for item in samples]
    sizes = [item["response_bytes"] for item in samples if item["response_bytes"] is not None]
    successes = sum(1 for item in samples if item["success"])
    return {
        "samples": len(samples),
        "successes": successes,
        "failures": len(samples) - successes,
        "failure_rate_pct": round((len(samples) - successes) * 100 / len(samples), 2) if samples else None,
        "mean_duration_ms": round(statistics.mean(durations), 2) if durations else None,
        "median_duration_ms": round(statistics.median(durations), 2) if durations else None,
        "min_duration_ms": min(durations) if durations else None,
        "max_duration_ms": max(durations) if durations else None,
        "mean_response_bytes": round(statistics.mean(sizes), 2) if sizes else None,
        "observations": samples,
    }


def _resource_usage() -> Dict[str, Any]:
    try:
        import resource
        usage = resource.getrusage(resource.RUSAGE_SELF)
        return {
            "status": "AVAILABLE",
            "process_max_rss_platform_units": usage.ru_maxrss,
            "measured_process": "benchmark client, not the Flask server",
        }
    except (ImportError, AttributeError):
        return {"status": "NOT_AVAILABLE"}


def run(base_url: str, repeats: int, concurrency: int) -> Dict[str, Any]:
    cases = {
        "health": ("GET", "/health", None),
        "ready": ("GET", "/ready", None),
        "operations_status": ("GET", "/api/operations/status", None),
        "dashboard": ("GET", "/", None),
        "traffic_analytics": ("GET", "/api/traffic/analytics", None),
        "flood_analytics": ("GET", "/api/flood/analytics", None),
        "energy_analytics": ("GET", "/api/energy/analytics", None),
        "multi_agent_analysis": ("POST", "/api/city-intelligence/analyze", {}),
        "traffic_simulation": (
            "POST",
            "/api/traffic/simulate",
            {"zone_id": "t-nagar", "demand_change_pct": 10, "capacity_change_pct": 0},
        ),
        "flood_simulation": (
            "POST",
            "/api/flood/simulate",
            {"zone_id": "t-nagar", "rainfall_change_pct": 10},
        ),
        "energy_simulation": (
            "POST",
            "/api/energy/simulate",
            {"zone_id": "t-nagar", "demand_change_pct": 10, "renewable_share_pct": 20, "efficiency_change_pct": 5},
        ),
    }
    results = {}
    for name, (method, path, body) in cases.items():
        results[name] = _summarize([
            _request(base_url, method, path, body)
            for _ in range(repeats)
        ])

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [
            executor.submit(_request, base_url, "GET", "/health")
            for _ in range(concurrency)
        ]
        concurrent_samples = [future.result() for future in as_completed(futures)]
    results["concurrent_health"] = _summarize(concurrent_samples)

    return {
        "measurement": {
            "base_url": base_url,
            "environment": os.getenv("APP_ENV", "unspecified by benchmark client"),
            "repeats_per_case": repeats,
            "health_concurrency": concurrency,
            "timeout_seconds": 60,
            "methodology": "Sequential HTTP requests per endpoint followed by concurrent health requests; wall-clock client timings.",
            "resource_usage": _resource_usage(),
        },
        "results": results,
    }


def run_test_client(repeats: int, concurrency: int) -> Dict[str, Any]:
    """Run the benchmark through Flask's test client without relying on host networking."""
    import sys
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if project_root not in sys.path:
        sys.path.insert(0, project_root)
    from app import create_app

    app = create_app()
    app.config["TESTING"] = True

    def request(method: str, path: str, body: Dict[str, Any] = None) -> Dict[str, Any]:
        started = time.perf_counter()
        try:
            client = app.test_client()
            response = client.open(
                path,
                method=method,
                json=body,
                headers={"Accept": "application/json"},
            )
            return {
                "success": response.status_code < 400,
                "status_code": response.status_code,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                "response_bytes": len(response.data),
            }
        except Exception as exc:
            return {
                "success": False,
                "status_code": None,
                "duration_ms": round((time.perf_counter() - started) * 1000, 2),
                "response_bytes": None,
                "error_type": type(exc).__name__,
            }

    cases = {
        "health": ("GET", "/health", None),
        "ready": ("GET", "/ready", None),
        "operations_status": ("GET", "/api/operations/status", None),
        "dashboard": ("GET", "/", None),
        "traffic_analytics": ("GET", "/api/traffic/analytics", None),
        "flood_analytics": ("GET", "/api/flood/analytics", None),
        "energy_analytics": ("GET", "/api/energy/analytics", None),
        "multi_agent_analysis": ("POST", "/api/city-intelligence/analyze", {}),
        "traffic_simulation": ("POST", "/api/traffic/simulate", {"zone_id": "t-nagar", "demand_change_pct": 10, "capacity_change_pct": 0}),
        "flood_simulation": ("POST", "/api/flood/simulate", {"zone_id": "t-nagar", "rainfall_change_pct": 10}),
        "energy_simulation": ("POST", "/api/energy/simulate", {"zone_id": "t-nagar", "demand_change_pct": 10, "renewable_share_pct": 20, "efficiency_change_pct": 5}),
    }
    results = {}
    for name, (method, path, body) in cases.items():
        results[name] = _summarize([
            request(method, path, body)
            for _ in range(repeats)
        ])
    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [
            executor.submit(request, "GET", "/health", None)
            for _ in range(concurrency)
        ]
        concurrent_samples = [future.result() for future in as_completed(futures)]
    results["concurrent_health"] = _summarize(concurrent_samples)
    return {
        "measurement": {
            "base_url": "Flask test client (in-process)",
            "environment": os.getenv("APP_ENV", "unspecified"),
            "repeats_per_case": repeats,
            "health_concurrency": concurrency,
            "timeout_seconds": None,
            "methodology": "In-process Flask test-client requests; wall-clock client timings.",
            "resource_usage": _resource_usage(),
        },
        "results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5000")
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument(
        "--test-client",
        action="store_true",
        help="Use Flask's in-process test client instead of network HTTP.",
    )
    args = parser.parse_args()
    if not 1 <= args.repeats <= 25:
        parser.error("--repeats must be between 1 and 25.")
    if not 1 <= args.concurrency <= 32:
        parser.error("--concurrency must be between 1 and 32.")
    report = (
        run_test_client(args.repeats, args.concurrency)
        if args.test_client
        else run(args.base_url, args.repeats, args.concurrency)
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
