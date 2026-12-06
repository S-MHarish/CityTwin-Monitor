-- CityTwin AI — Phase 5 Flood Intelligence Schema Migration
-- Extends 001_initial_schema.sql without modifying existing tables.

-- 1. Flood / Rainfall Observations
CREATE TABLE IF NOT EXISTS flood_observations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    observation_id VARCHAR(128) NOT NULL UNIQUE,
    zone_id VARCHAR(64) NOT NULL REFERENCES city_zones (zone_id) ON DELETE CASCADE,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    rainfall_amount DOUBLE PRECISION CHECK (rainfall_amount >= 0),
    rainfall_period VARCHAR(64) NOT NULL,
    geographic_context TEXT,
    observation_time TIMESTAMPTZ NOT NULL,
    data_source VARCHAR(120) NOT NULL,
    data_status VARCHAR(32) NOT NULL CHECK (data_status IN ('LIVE', 'CACHED', 'SYNTHETIC', 'UNAVAILABLE')),
    is_synthetic BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_flood_obs_zone_time ON flood_observations (zone_id, observation_time DESC);

-- 2. Calculated Flood Risk Assessments (kept separate from raw observations)
CREATE TABLE IF NOT EXISTS flood_risk_assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    zone_id VARCHAR(64) NOT NULL REFERENCES city_zones (zone_id) ON DELETE CASCADE,
    risk_score DOUBLE PRECISION CHECK (risk_score BETWEEN 0 AND 100),
    risk_category VARCHAR(32) NOT NULL CHECK (risk_category IN ('Low', 'Moderate', 'High', 'Very High', 'Unavailable')),
    confidence VARCHAR(120) NOT NULL,
    excluded_factors JSONB NOT NULL DEFAULT '[]'::jsonb,
    contributing_factors JSONB NOT NULL DEFAULT '[]'::jsonb,
    data_source VARCHAR(120) NOT NULL,
    data_status VARCHAR(32) NOT NULL CHECK (data_status IN ('LIVE', 'CACHED', 'SYNTHETIC', 'UNAVAILABLE')),
    is_synthetic BOOLEAN NOT NULL DEFAULT FALSE,
    assessed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_flood_assess_zone_time ON flood_risk_assessments (zone_id, assessed_at DESC);

-- 3. Hypothetical Rainfall Scenarios
CREATE TABLE IF NOT EXISTS flood_scenarios (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    zone_id VARCHAR(64) NOT NULL REFERENCES city_zones (zone_id) ON DELETE CASCADE,
    scenario_name VARCHAR(64) NOT NULL,
    rainfall_multiplier DOUBLE PRECISION NOT NULL CHECK (rainfall_multiplier >= 0),
    additional_rainfall_mm DOUBLE PRECISION NOT NULL CHECK (additional_rainfall_mm >= 0),
    scenario_rainfall_mm DOUBLE PRECISION NOT NULL CHECK (scenario_rainfall_mm >= 0),
    modelled_risk_score DOUBLE PRECISION CHECK (modelled_risk_score BETWEEN 0 AND 100),
    risk_category VARCHAR(32) NOT NULL,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_flood_scenarios_zone ON flood_scenarios (zone_id, created_at DESC);
