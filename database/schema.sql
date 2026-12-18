-- schema.sql

-- Clean existing tables for local resets
DROP TABLE IF EXISTS file_ingestions;
DROP TABLE IF EXISTS readings;
DROP TABLE IF EXISTS sensors;
DROP TABLE IF EXISTS houses;

-- 1. Houses Table
CREATE TABLE houses (
    id UUID PRIMARY KEY DEFAULT uuidv7(),
    name VARCHAR(100) NOT NULL,
    address TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

-- 2. Sensors Table
CREATE TABLE sensors (
    id UUID PRIMARY KEY DEFAULT uuidv7(),
    house_id UUID NOT NULL REFERENCES houses(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    sensor_type VARCHAR(50) NOT NULL, -- e.g., 'temperature', 'humidity', 'co2'
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    -- Enforces composite uniqueness so foreign keys can validate the house-sensor pair
    CONSTRAINT uq_sensor_house UNIQUE (id, house_id)
);

-- 3. Sensor Readings Table
CREATE TABLE readings (
    -- UUIDv7 derived from recorded_at by the application, NOT from insert time,
    -- so backfilled readings sit at their place in the time series (ADR-001).
    -- No DEFAULT on purpose: an insert that forgets the id fails loudly instead
    -- of silently getting an insert-time id.
    id UUID PRIMARY KEY,
    house_id UUID NOT NULL,
    sensor_id UUID NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    metric_value DOUBLE PRECISION NOT NULL,
    metadata JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    -- Composite FK: Guarantees sensor exists AND belongs to the stated house
    CONSTRAINT fk_readings_sensor_house
        FOREIGN KEY (sensor_id, house_id)
        REFERENCES sensors(id, house_id)
        ON DELETE RESTRICT,

    -- The id's 48-bit millisecond timestamp must equal recorded_at (truncated
    -- to milliseconds). Both functions are IMMUTABLE as used here.
    CONSTRAINT chk_readings_id_matches_recorded_at
        CHECK (uuid_extract_timestamp(id) = date_trunc('milliseconds', recorded_at, 'UTC')),

    -- Deduplication constraint for ON CONFLICT DO NOTHING. Its index also
    -- serves sensor-filtered keyset pages (backward scan on recorded_at), so
    -- there is no separate (sensor_id, recorded_at, id) index (ADR-001).
    CONSTRAINT uq_sensor_reading_time UNIQUE (sensor_id, recorded_at)
);

-- 4. Keyset Pagination Indexes (DESC chronological scan)
-- Sensor-filtered pages use uq_sensor_reading_time (see above).
CREATE INDEX idx_readings_house_keyset
    ON readings (house_id, recorded_at DESC, id DESC);

CREATE INDEX idx_readings_global_keyset
    ON readings (recorded_at DESC, id DESC);

-- 5. File Ingestions Table
CREATE TABLE file_ingestions (
    id UUID PRIMARY KEY DEFAULT uuidv7(),
    device_id UUID NOT NULL,
    file_hash CHAR(64) NOT NULL, -- SHA-256 hex digest
    file_path TEXT NOT NULL,
    metadata JSONB DEFAULT '{}'::jsonb,
    original_filename VARCHAR(255) NOT NULL,
    file_size_bytes BIGINT NOT NULL,
    file_count INT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),

    -- Idempotency key: identical payload from the same device
    CONSTRAINT uq_device_file_hash UNIQUE (device_id, file_hash)
);

CREATE INDEX idx_file_ingestions_lookup
    ON file_ingestions (device_id, file_hash);

CREATE INDEX idx_file_ingestions_status
    ON file_ingestions (status);
