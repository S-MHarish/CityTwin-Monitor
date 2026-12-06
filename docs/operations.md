# Operations Runbook

## Endpoints

| Method | Path | Purpose | Response behavior |
|---|---|---|---|
| GET | `/health` | Flask process responds | `200` with app/version/timestamp |
| GET | `/ready` | Local startup essentials are present | `200` when ready, `503` if local essentials are missing; optional integrations appear under dependencies |
| GET | `/api/operations/status` | Component diagnostics and bounded process measurements | `200` with `{success, message, data}` |
| GET | `/api/system/status` | Backwards-compatible legacy status plus current operations details | `200` with the established envelope |

`/health` is intentionally lightweight. Readiness requires the frontend entrypoint and local
application/agent/simulation registrations; a missing Gemini key or an unavailable external
source is reported as degraded, not treated as an application startup crash.

The Operations Center reports:

- Application status, version, environment, database storage mode, Gemini configuration
  state, weather and geographic source status, multi-agent and simulation state.
- Rolling in-process HTTP timing/status samples (up to 500 requests), external call samples
  (up to 200), and recent safe error metadata (up to 20).
- Average and approximate p95 HTTP latency when a sample exists. Until then, it returns
  `NOT_AVAILABLE`; no uptime or latency is synthesized.
- Source diagnostics with status, severity, check timestamp, safe message, and remediation.

Gemini status is configuration-only (`NOT_CONFIGURED` or `CONFIGURED_UNCHECKED`) until an
actual agent analysis calls it. This endpoint does not send a test prompt or reveal credentials.
External status refreshes are cached for `OPERATIONS_CACHE_TTL_SECONDS` (default 30 seconds).
Open-Meteo and Overpass reuse their existing process-local caches (default 300 seconds).

## Logs and correlation

The Flask process emits one JSON object per log event to stdout/stderr. Request completion
records a generated `X-Request-ID`, method, matched route template (not raw path parameters),
HTTP status, and elapsed time. Error events contain the route template and status only.
Unhandled exceptions include stack frames in server logs while exception messages are
redacted. Request bodies, query strings, API keys, passwords, user data, and tokens are not
intentionally logged.

External weather/geographic/database/Gemini failures and agent failures log component,
exception type/status, and durations where available; they do not log response payloads,
credential-bearing URLs, or external provider messages. Simulation failures increment a
process-local counter when the route returns a server error. Client-side 4xx validation
responses are not considered simulation-engine failures.

## Health triage

1. Request `/health`. If unavailable, check the host process, binding address, and port.
2. Request `/ready`. If `ready=false`, verify the package/frontend files are present.
3. Read each component in `/api/operations/status`; check its remediation text.
4. `database=NOT_CONNECTED` means local JSON fallback mode; it is not proof of persistent
   cloud storage.
5. `gemini=NOT_CONFIGURED` means rule-based Phase 7 summaries remain active. A configured
   Gemini credential is not proof of successful provider connectivity.
6. Weather/geographic `CACHED` means the app can serve prior data; `UNAVAILABLE` means a
   fresh source result is not available. Flood assessments remain modelled risk, not confirmed
   flooding; synthetic traffic/energy values retain their labels.
7. Agent `DEGRADED` means the latest report or process counter recorded agent failure. Review
   the report response source and per-agent status before rerunning.
8. Simulation `DEGRADED` means a server-side simulation error was recorded. Review server
   logs using the request correlation ID.

## Configuration and reliability limits

- Production uses `APP_ENV=production`; it disables debug and requires `SECRET_KEY` of at
  least 32 characters. Secure cookie flags are set even though the current dashboard does not
  use sessions.
- Set exact allowed origins in `CORS_ORIGINS`; wildcard CORS is rejected in production.
- Request bodies default to a 1 MiB maximum. External API timeouts default to 10 seconds;
  Gemini's existing timeout is 12 seconds.
- No request rate-limiting package is present. Apply any edge/API limits only using verified
  host features; none are assumed here.
- JSON fallback, energy scenario persistence, analysis reports, caches, locks, metrics, and
  error records are local/process-only. Ephemeral storage and multiple replicas can lose or
  diverge this state.
- Diagnostics call the existing weather/geographic services on refresh and can take up to the
  configured external timeout per source. Health checks do not perform these calls.
- No historical monitoring backend, durable telemetry, token-usage reporting, or provider
  cost accounting is available. Gemini token usage is not reported because the integration
  does not parse a verified usage field.
- Graceful process termination is delegated to the WSGI server/host. The host's signal and
  lifecycle behavior must be confirmed for a specific deployment.

## Local checks

```powershell
.\venv\Scripts\python.exe -m unittest discover -s tests -v
```

In another terminal while the production WSGI server is running:

```powershell
Invoke-WebRequest http://127.0.0.1:5000/health
Invoke-WebRequest http://127.0.0.1:5000/ready
Invoke-WebRequest http://127.0.0.1:5000/api/operations/status
```
