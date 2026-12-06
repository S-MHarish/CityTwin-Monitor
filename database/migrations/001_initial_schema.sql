-- CityTwin AI — Phase 3 Initial PostgreSQL / Supabase Schema
-- Run this migration in the Supabase SQL Editor or via psql.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- 1. City Zones
CREATE TABLE IF NOT EXISTS city_zones (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    zone_id VARCHAR(64) NOT NULL UNIQUE,
    zone_name VARCHAR(120) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    description TEXT,
    zone_type VARCHAR(100) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_city_zones_zone_id ON city_zones (zone_id);

-- 2. Weather Observations
CREATE TABLE IF NOT EXISTS weather_observations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    temperature DOUBLE PRECISION CHECK (temperature BETWEEN -90 AND 70),
    humidity DOUBLE PRECISION CHECK (humidity BETWEEN 0 AND 100),
    precipitation DOUBLE PRECISION CHECK (precipitation >= 0),
    wind_speed DOUBLE PRECISION CHECK (wind_speed >= 0),
    observation_time TIMESTAMPTZ NOT NULL,
    retrieved_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    source VARCHAR(100) NOT NULL,
    CONSTRAINT uq_weather_obs_location_time_source UNIQUE (latitude, longitude, observation_time, source)
);

CREATE INDEX IF NOT EXISTS idx_weather_obs_retrieved_at ON weather_observations (retrieved_at DESC);

-- 3. Geographic Features
CREATE TABLE IF NOT EXISTS geographic_features (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    feature_id VARCHAR(128) NOT NULL UNIQUE,
    feature_type VARCHAR(64) NOT NULL,
    feature_name VARCHAR(255) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    zone_id VARCHAR(64) REFERENCES city_zones (zone_id) ON DELETE SET NULL,
    source VARCHAR(100) NOT NULL,
    retrieved_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_geo_features_type ON geographic_features (feature_type);
CREATE INDEX IF NOT EXISTS idx_geo_features_zone_id ON geographic_features (zone_id);

-- 4. Data Sources
CREATE TABLE IF NOT EXISTS data_sources (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_name VARCHAR(100) NOT NULL UNIQUE,
    source_type VARCHAR(64) NOT NULL,
    source_url TEXT,
    data_status VARCHAR(32) NOT NULL CHECK (data_status IN ('LIVE', 'CACHED', 'SYNTHETIC', 'UNAVAILABLE', 'NOT_CONNECTED')),
    last_updated TIMESTAMPTZ,
    description TEXT
);

-- 5. Collection Logs
CREATE TABLE IF NOT EXISTS collection_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    source_name VARCHAR(100) NOT NULL,
    status VARCHAR(32) NOT NULL CHECK (status IN ('LIVE', 'CACHED', 'SYNTHETIC', 'UNAVAILABLE', 'NOT_CONNECTED')),
    records_collected INTEGER NOT NULL DEFAULT 0 CHECK (records_collected >= 0),
    error_message TEXT,
    collected_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_collection_logs_collected_at ON collection_logs (collected_at DESC);

-- 6. Demonstration Measurements (Synthetic / Placeholder Data Only)
CREATE TABLE IF NOT EXISTS demonstration_measurements (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    zone_id VARCHAR(64) NOT NULL REFERENCES city_zones (zone_id) ON DELETE CASCADE,
    category VARCHAR(64) NOT NULL,
    metric_name VARCHAR(120) NOT NULL,
    metric_value DOUBLE PRECISION NOT NULL,
    unit VARCHAR(32) NOT NULL,
    is_synthetic BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_demo_measurement UNIQUE (zone_id, category, metric_name)
);

CREATE INDEX IF NOT EXISTS idx_demo_measurements_zone_cat ON demonstration_measurements (zone_id, category);
