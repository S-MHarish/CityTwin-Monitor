# Deployment Preparation

## Status and platform verification

This repository is prepared for a conventional WSGI deployment using Waitress. No deployment
was initiated from this workspace. Infriqa's public `/deploy`, `/ai-app-hosting`, and `/guide`
pages were inspected, but the accessible responses were client-rendered application shells and
did not establish a supported Python runtime, build/start contract, environment-variable UI,
port injection, storage persistence, health-check configuration, log access, monitoring, or
rollback behavior. No authenticated Infriqa account or account-capability interface is
available in this environment.

Accordingly, this project does **not** contain an Infriqa-specific manifest or unverified
platform commands. Confirm the runtime and supported settings in the actual account before
creating a platform deployment. The platform-specific steps below are conditional checklists,
not claims about Infriqa features.

## Local production requirements

- Python version: use the version declared/supported by the selected platform and verify all
  pinned dependencies there. The development environment used for this implementation is
  Python 3.14.2; this alone does not establish Infriqa compatibility.
- Install dependencies: `pip install -r requirements.txt`.
- WSGI module: `wsgi:app`.
- WSGI server: Waitress (`waitress==3.0.2`).
- Bind address and port: configure `HOST=0.0.0.0` and the platform-provided `PORT`; invoke
  Waitress with `--listen=<HOST>:<PORT>`.
- Debug: `APP_ENV=production` forces debug off.
- Secret: supply `SECRET_KEY` through the platform's secret mechanism, at least 32 characters.
- CORS: set `CORS_ORIGINS` to a comma-separated allowlist of exact trusted origins, or leave
  empty for same-origin use. Wildcard CORS is rejected in production.
- Request body cap: `MAX_CONTENT_LENGTH` defaults to 1 MiB.
- Optional integrations: configure `SUPABASE_URL`, `SUPABASE_KEY`, `GEMINI_API_KEY`, and
  `GEMINI_MODEL` only when required. Never add keys to frontend assets or commit them.
- External-source controls: `API_TIMEOUT_SECONDS` defaults to 10 seconds;
  `CACHE_TTL_SECONDS` defaults to 300 seconds.

Example local PowerShell start (use a secure secret from a password manager or secret store):

```powershell
$env:APP_ENV = "production"
$env:SECRET_KEY = "<secure value of at least 32 characters>"
$env:HOST = "0.0.0.0"
$env:PORT = "5000"
.\venv\Scripts\waitress-serve.exe --listen="$($env:HOST):$($env:PORT)" --threads=4 wsgi:app
```

## Conditional Infriqa account procedure

Before deploying, an account operator must verify the following directly in Infriqa's
authenticated project settings and provider documentation:

1. The supported Python version is compatible with `requirements.txt`.
2. The application can run a WSGI service and accepts a custom start command.
3. The service listens on the injected port and can bind to `0.0.0.0`.
4. The platform can provide the required environment variables privately.
5. Whether the filesystem is ephemeral and whether writable persistent storage is available.
6. How application logs, readiness probes, deployment history, and rollback are actually
   exposed and configured.
7. Whether outbound access to Supabase, Gemini, Open-Meteo, and Overpass is permitted.

If supported by the account, configure the start command as the equivalent of:

```text
waitress-serve --listen=0.0.0.0:$PORT --threads=4 wsgi:app
```

Do not paste this command into Infriqa until its shell/variable-expansion contract has been
confirmed. Some platforms provide a fixed port or a different start-command format.

### Environment checklist

Required in production:

- `APP_ENV=production`
- `SECRET_KEY` (32+ characters)
- `HOST=0.0.0.0` (unless the platform documents a different binding requirement)
- `PORT` (only if injected/required)
- `CORS_ORIGINS` (only for approved cross-origin clients)

Optional:

- `SUPABASE_URL`, `SUPABASE_KEY`
- `GEMINI_API_KEY`, `GEMINI_MODEL`
- `OPEN_METEO_BASE_URL`, `OVERPASS_API_URL`
- `API_TIMEOUT_SECONDS`, `CACHE_TTL_SECONDS`, `OPERATIONS_CACHE_TTL_SECONDS`
- `LOG_LEVEL`, `MAX_CONTENT_LENGTH`

## Post-deployment verification checklist

Only report a deployment as successful after testing the actual assigned URL. From a trusted
operator workstation, check:

```powershell
Invoke-WebRequest https://<verified-host>/health
Invoke-WebRequest https://<verified-host>/ready
Invoke-WebRequest https://<verified-host>/api/operations/status
Invoke-WebRequest https://<verified-host>/
```

Then confirm the frontend static JavaScript/CSS, the existing `/api/traffic/analytics`,
`/api/flood/analytics`, and `/api/energy/analytics` routes, and an agent analysis. Verify
observed provenance and partial-failure behavior without placing secrets in URLs or command
history. The operational API reports `NOT_CONNECTED` or `UNAVAILABLE` dependencies without
claiming a healthy external service.

## Storage, logs, health checks, rollback

- JSON fallback stores and energy scenarios are local files. They are not durable when a
  platform uses ephemeral instances or multiple replicas.
- Coordinator locks, latest report, diagnostic cache, recent errors, and performance samples
  exist only in process memory. Multi-instance status and duplicate-run protection are not
  distributed.
- Configure `/health` as a process liveness check only if the platform supports custom probes.
  `/ready` checks local essentials; optional data providers can be degraded while the app stays
  ready.
- JSON logs go to standard output/error for capture by a host that supports it. Infriqa log
  ingestion/retention is unverified.
- Use the platform's documented release history to roll back to the last known-good deployment
  if available. Rollback capability and command are unverified here; no rollback command is
  asserted.

## Current deployment state

No Infriqa account connection, platform confirmation, deployment action, deployed URL, or live
cloud verification was available. A project owner must provide account-side runtime/start/
port/storage/logging guidance or complete the conditional setup and share the non-secret
deployment URL for verification.
