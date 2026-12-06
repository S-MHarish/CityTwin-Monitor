# Performance Test Report

## Status

The reproducible test harness is `scripts/measure_performance.py`. On 2026-12-06, one
in-process Flask test-client sample was recorded with 1 repeat and 4 concurrent health
requests. This is a development-machine/app-factory measurement, not a production or
network-through-Waitress baseline.

## Methodology

- Start the production-configured app with Waitress and no development reloader.
- Send sequential requests to `/health`, `/`, Phase 4 traffic analytics, Phase 5 flood
  analytics, Phase 6 energy analytics, one Phase 7 multi-agent analysis, and one existing
  traffic simulation.
- Then issue a configurable number of concurrent `/health` calls (default 4).
- Record client wall-clock duration, status code, response byte count, success/failure rate,
  min/mean/median/max, and each individual observation.
- Default timeout is 60 seconds; repeat and concurrency values are bounded by the script.
- Resource usage reports only benchmark-client peak RSS where the host Python exposes it.
  It does not measure the server process. A missing metric is reported as `NOT_AVAILABLE`.
- Network-backed analytics/agent calls may use real external providers or their configured
  caches/fallbacks. Results are specific to the machine, network, cache state, provider
  availability, and configured credentials.

## Results

Pending execution against the local production-mode WSGI process. No baseline, improvement,
cloud performance, provider cost, or savings claim is made before genuine measurements exist.

## Recorded local test-client results

| Case | Successes | Failures | Mean duration | Response bytes |
|---|---:|---:|---:|---:|
| `/health` | 1 | 0 | 229.50 ms | 220 |
| `/ready` | 1 | 0 | 1598.39 ms | 489 |
| `/api/operations/status` | 1 | 0 | 2.09 ms | 3521 |
| `/` dashboard | 1 | 0 | 145.06 ms | 49208 |
| Traffic analytics | 1 | 0 | 3.62 ms | 967 |
| Flood analytics | 1 | 0 | 4.12 ms | 1597 |
| Energy analytics | 1 | 0 | 4.17 ms | 1810 |
| Multi-agent analysis | 1 | 0 | 23.77 ms | 28880 |
| Traffic simulation | 1 | 0 | 3.87 ms | 1065 |
| Flood simulation | 1 | 0 | 2.57 ms | 1589 |
| Energy simulation | 1 | 0 | 6.75 ms | 1050 |
| Concurrent `/health` (4) | 4 | 0 | 2.83 ms | 220 |

The `/ready` result included the first Geographic/Overpass diagnostics probe and took longer
than cached/lightweight checks. Resource metrics were `NOT_AVAILABLE`; no CPU or memory
numbers are claimed. The external provider/network state is not a production baseline.

## Reproduce

In-process test-client measurement:

```powershell
.\venv\Scripts\python.exe scripts\measure_performance.py --test-client --repeats 1 --concurrency 4
```

Network measurement against a verified running server:

```powershell
.\venv\Scripts\python.exe scripts\measure_performance.py --base-url http://127.0.0.1:5000 --repeats 1 --concurrency 4
```

For a stronger local sample, increase `--repeats` (maximum 25) and `--concurrency` (maximum
32), and record the full JSON output along with platform/Python version, cache conditions,
provider statuses, and the tested server configuration.
