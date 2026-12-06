# CityTwin AI

**An Agentic AI-Powered Smart City Digital Twin Platform**

---

## 1. Project Introduction

CityTwin AI is a modular smart-city digital twin platform designed to unify urban telemetry, geospatial visualization, predictive analytics, and multi-agent AI reasoning into a single command-and-control dashboard.

Implemented phases:
- **Phase 1:** Project Foundation
- **Phase 2:** Interactive City Map (Chennai, Tamil Nadu, India)
- **Phase 3:** Data Collection and Database Integration (Open-Meteo, Overpass, Supabase/fallback)
- **Phase 4:** Traffic Intelligence System
- **Phase 5:** Flood Intelligence System
- **Phase 6:** Energy Intelligence System
- **Phase 7:** Multi-Agent AI System
- **Phase 9:** Cloud Deployment Preparation, Operations & Monitoring

Phase 8 is not implemented in the inspected workspace; this change adds Phase 9 operational
readiness around the existing application without implementing intervening or future product
features.

## 2. Phase 5 — Flood Intelligence System

### Data Sources & Transparency
- **Rainfall:** City-level current precipitation/rainfall and 12-hour hourly forecast from **Open-Meteo API** (`13.0827, 80.2707`), explicitly labelled as city-level weather context rather than zone-level rain gauges.
- **Geographic Context:** Approximate Chennai demonstration zone context (`city_zones.json`) combined with OpenStreetMap Overpass `water_body` features when available.
- **Terrain / Elevation:** Unavailable in Phase 5 (no verified DEM source configured). Elevation is **never invented**.

### Risk Scoring Methodology & Assumptions
In [`backend/services/flood_analysis_service.py`](backend/services/flood_analysis_service.py):
- **Conceptual Prototype Weights:** `50%` Rainfall indicators, `30%` Geographic context, `20%` Terrain/elevation.
- **Dynamic Weight Re-normalization:** Because terrain/elevation is unavailable, it is excluded and active weights re-normalize to **62.5% Rainfall / 37.5% Geographic Context**, with confidence explicitly marked as **Reduced**.
- **Risk Categories:** `Low` (`< 25`), `Moderate` (`25–49.99`), `High` (`50–74.99`), `Very High` (`>= 75`).
- **Limitation:** High modelled risk or high rainfall does **not** confirm flooding or predict inundation depth.

### Database Migrations
Execute [`database/migrations/002_flood_schema.sql`](database/migrations/002_flood_schema.sql) after `001_initial_schema.sql` to create `flood_observations`, `flood_risk_assessments`, and `flood_scenarios`.

## 3. API Endpoint Documentation

### Phase 1–4 Endpoints
- `GET /`, `GET /health`, `GET /api/system/info`, `GET /api/system/status`
- `GET /api/city/*` (Phase 2)
- `GET|POST /api/data/*` (Phase 3)
- `GET|POST /api/traffic/*` (Phase 4)

### Phase 5 (Flood Intelligence)
- `GET /api/flood/overview` — Rainfall observation count, analyzed zones, priority zone count, data availability
- `GET /api/flood/zones` — Zone-level modelled flood-risk indicators and methodology
- `GET /api/flood/zones/<zone_id>` — Detailed assessment for one zone (`404` if unknown)
- `GET /api/flood/hotspots` — Ranked priority areas for further investigation
- `GET /api/flood/rainfall` — City-level rainfall observations and hourly forecast
- `GET /api/flood/map` — Map-ready modelled risk zones, flood markers, and water-body features
- `GET /api/flood/analytics` — Chart.js-ready rainfall timeline & risk distributions
- `POST /api/flood/simulate` — Hypothetical rainfall scenarios (`Baseline`, `Increased rainfall`, `Heavy rainfall assumption`)
- `GET /api/flood/recommendations` — Rule-based drainage & data-gap recommendations

### Phase 6 (Energy Intelligence)
- `GET /api/energy/overview` — Total consumption, peak demand, renewable percentage, and estimated emissions
- `GET /api/energy/zones` — Zone-level energy analysis
- `GET /api/energy/zones/<zone_id>` — One-zone energy details (`404` for unknown zones)
- `GET /api/energy/high-demand` — Zones classified High or Very High
- `GET /api/energy/map` — Leaflet-ready synthetic energy zone summaries
- `GET /api/energy/analytics` — Chart.js consumption, renewable, demand, and emissions data
- `POST /api/energy/simulate` — Hypothetical consumption, renewable, efficiency, and emissions scenario
- `GET /api/energy/recommendations` — Deterministic rule-based energy optimization recommendations
- `GET /api/energy/data-status` — Energy source status and Supabase/fallback database status

Phase 6 data is synthetic demonstration data. The energy observations are clearly labelled
`SYNTHETIC`, and no live electricity-grid connection is claimed. Estimated emissions use a
configurable assumption of `0.86 kg CO2e/kWh` of non-renewable electricity until a verified
regional factor is configured. Demand categories are configurable in
`backend/services/energy_analysis_service.py`: Low below 15,000 kWh, Moderate below 22,000 kWh,
High below 28,000 kWh, and Very High at 28,000 kWh or more.

### Phase 7 (Multi-Agent AI)
- The Central City Intelligence Coordinator invokes the existing Phase 4 traffic, Phase 5
  flood, and Phase 6 energy services. It validates each structured result, retains valid
  outputs when another agent fails, then passes only usable results to the City Planning Agent.
- The planning agent finds shared affected zones, includes source findings as evidence, and
  proposes only recommendations linked to supporting findings. Shared zones are investigation
  priorities; they do not prove causation.
- Agent outputs include `agent_name`, `status`, `summary`, `affected_zones`, `key_findings`,
  `recommendations`, `data_sources`, `data_status`, `data_provenance`, `confidence`,
  `generated_at`, `execution_duration_ms`, and `response_source`. Failed outputs include
  sanitized error type/message details. Supported source statuses remain `LIVE`, `CACHED`,
  `SYNTHETIC`, `UNAVAILABLE`, and `NOT_CONNECTED`.
- Flood findings are explicitly modelled indicators, never confirmed floods. Energy emissions
  remain estimates using the Phase 6 assumed factor. Confidence describes source and method
  limitations; it is not statistical validation.

Endpoints use the common `{success, message, data}` response envelope:

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/agents/status` | Coordinator, agent, and Gemini configuration status (no secrets) |
| GET | `/api/agents` | Agent registry |
| POST | `/api/agents/run` | Run the coordinated analysis |
| GET | `/api/agents/results` | Latest execution result |
| GET | `/api/agents/traffic` | Run the traffic agent |
| GET | `/api/agents/flood` | Run the flood agent |
| GET | `/api/agents/energy` | Run the energy agent |
| GET | `/api/agents/city-planning` | Run domain analyses and cross-domain planning |
| POST | `/api/city-intelligence/analyze` | Run the Central Coordinator |
| GET | `/api/city-intelligence/report` | Retrieve the latest combined report |

Analysis POST endpoints accept an empty request or `{}`. Invalid JSON, non-object bodies, and
unsupported request options return `400`. A running analysis is not started a second time in
the same application process; a duplicate request returns `202`. A complete report returns
`200`; a report with failed or incomplete agents returns `207` and keeps valid partial results.

The combined report records domain findings, cross-domain evidence, affected priority zones,
coordinated recommendations, source-by-source provenance, agent execution status, data gaps,
limitations, and the AI/fallback response source. The dashboard renders this report and partial
agent results through the real Flask API.

Optional Gemini configuration:

```text
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.0-flash
```

Gemini calls occur only on the Flask backend. Without a configured key or if the API fails,
CityTwin uses a deterministic rule-based fallback and reports `RULE_BASED_FALLBACK`.
The Gemini response may refine text only; numerical findings remain sourced from the
Phase 4–6 deterministic services and are never invented or trusted as measurements.

## 4. How to Run and Test

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` and select **Flood Intelligence** in the sidebar, or toggle **Flood risk overlay (Modelled)** on the Overview map.

For Phase 6, select **Energy Intelligence**, and optionally enable **Energy demand overlay (Synthetic)** on the Overview map.

For Phase 7, select **AI Command Center** and click **Run City Intelligence Analysis**.
Set `GEMINI_API_KEY` and optionally `GEMINI_MODEL` in the backend `.env` to enable Gemini;
the key is never sent to browser code. Gemini has a bounded request timeout and its response
must pass JSON and factual-output checks. Missing credentials, request errors, and malformed
or unsupported model output use the deterministic `RULE_BASED_FALLBACK`. Numerical facts
always remain from the existing Python analytics services.

Run the automated Phase 7/API/frontend-contract and Phase 1–6 regression tests with:

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

Or activate the environment and run the same `python -m unittest discover -s tests -v`
command. Tests mock external AI and weather/geographic calls; they do not require a Gemini
credential or live external API access.

### Phase 7 known limitations
- This remains a Chennai demonstration system. Traffic and energy observations and zone
  boundaries are synthetic/approximate; the flood model is a prototype based on city-level
  rainfall context, approximate geographic assumptions, and incomplete terrain data.
- Data overlap does not establish cause, confirmed hazards, or policy effectiveness. Planning
  recommendations are prioritization suggestions, not emergency instructions.
- The concurrency guard and latest report are in-memory and process-local; they are not a
  distributed job queue or durable report store.
- Optional Gemini content is explanatory only. The deterministic summary and measurements
  remain authoritative and are preserved when the model is unavailable or rejected.

## 5. Phase 9 — Operations and Deployment Preparation

- Production configuration is selected with `APP_ENV=production`. It disables debug, requires
  a `SECRET_KEY` of at least 32 characters, enables secure/HTTP-only/SameSite=Lax session
  cookies, rejects wildcard CORS, and limits request bodies (default 1 MiB).
- `wsgi.py` exposes the Flask application to Waitress, pinned in `requirements.txt`. The
  development entry point remains available with `python app.py`.
- `GET /health` checks that the Flask process responds. `GET /ready` checks local startup
  essentials and separately reports optional dependency degradation. `GET
  /api/operations/status` reports database, Gemini configuration, weather/geographic source,
  agent, simulation, bounded latency samples, and safe recent-error metadata.
- JSON logs include a generated request ID, route template, method, status, and duration.
  Exception stack frames are retained in server logs while exception messages are redacted;
  no query strings, request bodies, or credentials are logged.
- The CITY OPERATIONS CENTER renders backend-reported state only. Latency and error data are
  bounded, in-process measurements, not uptime guarantees or durable monitoring.
- Configure secrets in the deployment platform's secret manager. `.env.example` is a local
  checklist, not a production secrets file. Do not expose Gemini or Supabase keys to frontend
  code.

See [docs/operations.md](docs/operations.md), [docs/deployment.md](docs/deployment.md), and
[docs/performance-report.md](docs/performance-report.md) for runbooks, endpoint semantics,
measured performance, and deployment limitations.

### Production-mode local run

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:APP_ENV = "production"
$env:SECRET_KEY = "<provide a securely generated value of at least 32 characters>"
$env:HOST = "0.0.0.0"
$env:PORT = "5000"
.\venv\Scripts\waitress-serve.exe --listen="$($env:HOST):$($env:PORT)" --threads=4 wsgi:app
```

In another PowerShell window:

```powershell
Invoke-WebRequest http://127.0.0.1:5000/health
Invoke-WebRequest http://127.0.0.1:5000/ready
Invoke-WebRequest http://127.0.0.1:5000/api/operations/status
```

Measure the running local service using the reproducible HTTP benchmark:

```powershell
.\venv\Scripts\python.exe scripts\measure_performance.py --base-url http://127.0.0.1:5000 --repeats 1 --concurrency 4
```

## 6. Roadmap

- Further phases require separate approval and are outside this Phase 9 implementation.
