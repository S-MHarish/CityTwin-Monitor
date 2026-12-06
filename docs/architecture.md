# CityTwin AI — System Architecture (Phases 1–9)

## Phase 7 Multi-Agent Architecture

```text
User Dashboard
      |
      v
Flask API (/api/city-intelligence/analyze)
      |
      v
Central City Intelligence Coordinator (single-run process-local lock)
      |
      +--> Traffic Intelligence Agent
      +--> Flood Intelligence Agent
      +--> Energy Intelligence Agent
      |
      v
Schema and provenance validation (each domain result independently)
      |
      v
City Planning Agent (validated domain results only)
      |
      v
Cross-domain evidence, recommendations, missing data + combined report
      |
      v
Optional Gemini explanation (validated) or RULE_BASED_FALLBACK
```

The agents reuse Phase 4–6 services and do not duplicate numeric calculations:

1. The coordinator starts Traffic, Flood, and Energy domain agents and records individual
   duration/status/error metadata.
2. The validator checks required fields, JSON-compatible values, timestamps, status enums,
   execution duration, and source provenance. Invalid results are replaced with explicit
   failed-agent records, not trusted as planning evidence.
3. The City Planning Agent ignores failed results, finds zones represented by at least two
   validated agents, and includes source findings and limitations in each cross-domain item.
   Recommendations carry supporting finding text. Zone overlap is not treated as causation.
4. The coordinator returns all valid findings and a partial report if a required agent or
   source is failed/incomplete. Only all-success execution is labelled `successful`.
5. Reports include source-by-source statuses, data gaps, limitations, execution metadata,
   agent results, planning results, and response source.

Gemini is optional and strictly backend-only. `GEMINI_API_KEY` and `GEMINI_MODEL` configure
the integration; `.env.example` documents the variables. The HTTP call has a 12-second timeout.
The model receives validated findings for summary-only use. JSON shape, summary length,
numeric references, and unsupported causal/confirmed-flood language are checked. Missing
credentials, network errors, malformed output, or rejected output select
`RULE_BASED_FALLBACK`. The deterministic report summary remains authoritative, and all
measurements/calculations always come from Python domain services. The API reports only
whether Gemini is configured/available; it never exposes the key.

Agent outputs have the required `agent_name`, `status`, `summary`, `affected_zones`,
`key_findings`, `recommendations`, `data_sources`, `data_status`, `confidence`, and
`generated_at` fields, plus `data_provenance`, `response_source`, and
`execution_duration_ms`. Failed results additionally include an error type and safe message.
Source labels preserve `LIVE`, `CACHED`, `SYNTHETIC`, `UNAVAILABLE`, and `NOT_CONNECTED`.
Multiple flood inputs are listed separately in `data_provenance` (city-level rainfall,
OpenStreetMap water bodies, approximate synthetic zone context, and unavailable terrain).

### Phase 7 API and operational behavior

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/agents/status` | Runtime agent registry and Gemini configuration status |
| GET | `/api/agents` | Registered agent list |
| POST | `/api/agents/run` | Run all domain agents and planning |
| GET | `/api/agents/results` | Latest execution result |
| GET | `/api/agents/traffic` | Traffic agent result |
| GET | `/api/agents/flood` | Flood agent result |
| GET | `/api/agents/energy` | Energy agent result |
| GET | `/api/agents/city-planning` | Domain results and cross-domain planning |
| POST | `/api/city-intelligence/analyze` | Run coordinator and create report |
| GET | `/api/city-intelligence/report` | Retrieve latest report |

Analysis POST requests accept no body or an empty JSON object. Other options and invalid
payloads return `400`; duplicate concurrent requests in the same process return `202`;
complete reports return `200`, while partial/incomplete reports return `207`. Responses use
the application-wide `{success, message, data}` JSON envelope. The coordinator lock and
latest report are process-local memory, not distributed or durable storage.

### Setup and test commands

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

Automated tests mock Gemini and external weather/geographic calls; no API credential is
required. See the project README for the endpoint catalog and data limitations.

## Phase 6 Energy Intelligence Data Flow

```text
Synthetic Energy Observations (backend/data/energy_observations.json)
          |
          v
Energy Validation (energy_model.py)
          |
          v
Energy Analysis (consumption, peak demand, renewable share, emissions, configurable thresholds)
          |
          v
Zone Demand, High-Demand, Chart, and Map Data
          |
          v
What-If Simulation (no mutation of source observations)
          |
          v
Deterministic Recommendations
          |
          v
Flask /api/energy/* -> energy.js + Chart.js + Leaflet overlay
```

### Energy calculation assumptions
- Consumption and peak demand are values in kWh and kW respectively.
- Renewable contribution is `renewable_energy_kwh / energy_consumption_kwh * 100`.
- Estimated carbon emissions are calculated from non-renewable consumption using a configurable
  emission factor. The default `0.86 kg CO2e/kWh` is explicitly an assumption, not a verified
  regional grid factor.
- Demand thresholds are 15,000 / 22,000 / 28,000 kWh for Low / Moderate / High / Very High.
- The efficiency indicator is illustrative; it is not an audited energy efficiency certificate.
- Simulation outputs are hypothetical. Demand, renewable contribution, and efficiency inputs
  are bounds-checked and applied deterministically without changing source observations.

Database migration: [`003_energy_schema.sql`](../database/migrations/003_energy_schema.sql)
creates `energy_observations`, `energy_assessments`, and `energy_scenarios`. With missing
Supabase credentials the existing local JSON fallback remains active and database status is
reported as `NOT_CONNECTED`.

## Phase 5 Flood Intelligence Data Flow

```text
Weather and Geographic Data (Open-Meteo rainfall + OSM water bodies + demo zone context)
          |
          v
Data Validation (flood_model.py -> validate_flood_observation)
          |
          v
Flood Analysis Engine (flood_analysis_service.py — dynamic weight re-normalization)
          |
          v
Zone Risk Indicators (Low / Moderate / High / Very High + confidence & excluded factors)
          |
          v
Hotspot Identification (flood_hotspot_service.py — priority areas for investigation)
          |
          v
Scenario Simulator (flood_simulation_service.py — Baseline / Increased / Heavy)
          |
          v
Recommendation Engine (flood_recommendation_service.py)
          |
          v
Flask APIs (flood_routes.py -> /api/flood/*)
          |
          v
Flood Dashboard and Map (flood.js + Chart.js + map.js Leaflet overlay)
```

## Phase 4 Traffic Intelligence Data Flow

```text
Traffic Data -> Data Validation -> Traffic Analysis Engine -> Hotspot Detection -> Scenario Simulator -> Recommendation Engine -> Flask APIs -> Traffic Dashboard & Map
```

## Phase 3 Data Collection Flow

```text
External Sources -> Data Collection Services -> Data Validation -> Database / Cache -> Data Aggregation -> Flask API -> Frontend Dashboard
```

## Phase 9 Production and Operations Layer

```text
Environment variables / secret store
            |
            v
Development or Production configuration -> Flask application factory
            |                                 |
            |                                 +--> request correlation + JSON logs
            |                                 +--> bounded in-process request samples
            v
Waitress WSGI server (wsgi:app) -> Flask routes and existing static frontend
            |
            +--> /health (process liveness)
            +--> /ready (local startup essentials + optional dependency states)
            +--> /api/operations/status
                    |
                    +--> Supabase/fallback database status
                    +--> existing Open-Meteo and Overpass service/cache status
                    +--> Gemini configuration only (no credential disclosure/probe)
                    +--> latest agent and simulation status
                    +--> measured process-local API/external-call latency and error samples
```

`create_app` selects `DevelopmentConfig` or `ProductionConfig` by `APP_ENV`. Production
disables debug, enforces a 32-character minimum `SECRET_KEY`, secure cookie flags, bounded
request size, and rejects wildcard CORS. `wsgi.py` exposes `app` for Waitress. The Flask
development server remains available only through `python app.py`.

Request middleware generates an opaque request ID, returns it as `X-Request-ID`, and logs
method, matched route template, response status, and elapsed time as JSON. It avoids raw
request paths/parameters, query strings, and request bodies. Server-side tracebacks omit
exception messages; configured credential values are redacted. Operational measurements and
error history have fixed in-process bounds and are diagnostic snapshots, not durable
monitoring or an uptime SLA.

Health and readiness are separate. `/health` confirms that the process can respond without
calling integrations. `/ready` reports local startup essentials and lists dependency states
without requiring optional Supabase, Gemini, weather, or geographic services to be configured.
`/api/operations/status` refreshes existing dependency services behind a short cache and
reports unavailable/degraded states with remediation hints. It does not expose environment
values or probe Gemini by sending data.

Production deployment is intentionally platform-neutral. Public Infriqa material available
for this implementation did not verify an account-specific Python runtime, start command,
port/environment contract, storage, log integration, health probes, monitoring, or rollback.
No platform-specific manifest or deployment success is claimed; account-specific setup is
documented in [`deployment.md`](deployment.md). The local fallback JSON, scenario persistence,
agent report, locks, caches, and diagnostics remain process/local-filesystem state and require
platform-persistent storage or future architecture work before multi-replica durability.

See [`operations.md`](operations.md) for diagnostic semantics and
[`performance-report.md`](performance-report.md) for reproducible measurements and limits.
