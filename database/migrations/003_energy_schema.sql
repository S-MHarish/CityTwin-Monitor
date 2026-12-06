-- CityTwin AI — Phase 6 Energy Intelligence Schema Migration
-- Extends 001_initial_schema.sql without modifying existing tables.

CREATE TABLE IF NOT EXISTS energy_observations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    observation_id VARCHAR(128) NOT NULL UNIQUE,
    zone_id VARCHAR(64) NOT NULL REFERENCES city_zones (zone_id) ON DELETE CASCADE,
    zone_name VARCHAR(128) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    energy_consumption_kwh DOUBLE PRECISION NOT NULL CHECK (energy_consumption_kwh >= 0),
    peak_demand_kw DOUBLE PRECISION NOT NULL CHECK (peak_demand_kw >= 0),
    renewable_energy_kwh DOUBLE PRECISION NOT NULL CHECK (renewable_energy_kwh >= 0),
    estimated_carbon_emissions_kg DOUBLE PRECISION CHECK (estimated_carbon_emissions_kg >= 0),
    observation_time TIMESTAMPTZ NOT NULL,
    data_source VARCHAR(160) NOT NULL,
    data_status VARCHAR(32) NOT NULL CHECK (data_status IN ('LIVE', 'CACHED', 'SYNTHETIC', 'UNAVAILABLE', 'NOT_CONNECTED')),
    is_synthetic BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_energy_obs_zone_time
    ON energy_observations (zone_id, observation_time DESC);

CREATE TABLE IF NOT EXISTS energy_assessments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    zone_id VARCHAR(64) NOT NULL REFERENCES city_zones (zone_id) ON DELETE CASCADE,
    energy_consumption_kwh DOUBLE PRECISION CHECK (energy_consumption_kwh >= 0),
    peak_demand_kw DOUBLE PRECISION CHECK (peak_demand_kw >= 0),
    renewable_contribution_pct DOUBLE PRECISION CHECK (renewable_contribution_pct BETWEEN 0 AND 100),
    estimated_carbon_emissions_kg DOUBLE PRECISION CHECK (estimated_carbon_emissions_kg >= 0),
    energy_efficiency_indicator DOUBLE PRECISION CHECK (energy_efficiency_indicator BETWEEN 0 AND 100),
    demand_category VARCHAR(32) NOT NULL CHECK (demand_category IN ('Low', 'Moderate', 'High', 'Very High', 'Unavailable')),
    data_source VARCHAR(160) NOT NULL,
    data_status VARCHAR(32) NOT NULL,
    is_synthetic BOOLEAN NOT NULL DEFAULT FALSE,
    assessed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_energy_assess_zone_time
    ON energy_assessments (zone_id, assessed_at DESC);

CREATE TABLE IF NOT EXISTS energy_scenarios (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    zone_id VARCHAR(64) REFERENCES city_zones (zone_id) ON DELETE CASCADE,
    scenario_name VARCHAR(64) NOT NULL,
    demand_change_pct DOUBLE PRECISION NOT NULL,
    renewable_contribution_pct DOUBLE PRECISION NOT NULL CHECK (renewable_contribution_pct BETWEEN 0 AND 100),
    efficiency_improvement_pct DOUBLE PRECISION NOT NULL CHECK (efficiency_improvement_pct BETWEEN 0 AND 50),
    estimated_consumption_kwh DOUBLE PRECISION NOT NULL CHECK (estimated_consumption_kwh >= 0),
    estimated_energy_saved_kwh DOUBLE PRECISION,
    estimated_emissions_kg DOUBLE PRECISION CHECK (estimated_emissions_kg >= 0),
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_energy_scenarios_zone
    ON energy_scenarios (zone_id, created_at DESC);
