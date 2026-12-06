# CityTwin AI — Database Architecture & Supabase Setup

## Overview

Phase 3 defines a PostgreSQL schema compatible with **Supabase** in [`migrations/001_initial_schema.sql`](migrations/001_initial_schema.sql).

### Tables
1. **`city_zones`**: Core demonstration/reference zones (`zone_id` unique key, coordinates, type).
2. **`weather_observations`**: Validated Open-Meteo observations with uniqueness constraint on `(latitude, longitude, observation_time, source)` to prevent duplicate records.
3. **`geographic_features`**: Urban infrastructure features (roads, water bodies, parks, buildings) linked to `city_zones(zone_id)`.
4. **`data_sources`**: Registry of external and internal data providers with standardized status (`LIVE`, `CACHED`, `SYNTHETIC`, `UNAVAILABLE`, `NOT_CONNECTED`).
5. **`collection_logs`**: Audit trail for each data collection run.
6. **`demonstration_measurements`**: Explicitly flagged synthetic/demo measurements (`is_synthetic = TRUE`) for domains without live sensors in Phase 3.

## How to Connect Supabase

1. Create a Supabase project at https://supabase.com.
2. Open the **SQL Editor** in your Supabase dashboard and execute `database/migrations/001_initial_schema.sql`.
3. Copy `.env.example` to `.env` in the project root and fill in:
   ```env
   SUPABASE_URL=https://your-project-ref.supabase.co
   SUPABASE_KEY=your-supabase-anon-or-service-role-key
   ```
4. Restart `python app.py`. The `database_service` will automatically detect the credentials and connect via Supabase REST (`/rest/v1/`).

## Local Development Fallback

When `SUPABASE_URL` or `SUPABASE_KEY` is not configured:
- `database_service` reports `NOT_CONNECTED`.
- The application continues running without crashing by storing observations, geographic features, and collection logs in an in-memory/local JSON fallback (`backend/data/local_fallback_store.json`) clearly marked as local development fallback storage.
