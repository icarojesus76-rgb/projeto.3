-- Oil & Gas Production Database Schema
-- PostgreSQL 16+

-- Fields table
CREATE TABLE IF NOT EXISTS fields (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    basin VARCHAR(100) NOT NULL,
    operator VARCHAR(200),
    country VARCHAR(50) DEFAULT 'Brazil',
    water_depth_m DECIMAL(10, 2)
);

-- Wells table
CREATE TABLE IF NOT EXISTS wells (
    id SERIAL PRIMARY KEY,
    well_name VARCHAR(50) NOT NULL UNIQUE,
    field_id INTEGER NOT NULL REFERENCES fields(id),
    well_type VARCHAR(20) CHECK (well_type IN ('producer', 'injector', 'observation')),
    completion_date DATE,
    total_depth_m DECIMAL(10, 2),
    reservoir VARCHAR(100),
    latitude DECIMAL(10, 6),
    longitude DECIMAL(10, 6)
);

-- Production daily table
CREATE TABLE IF NOT EXISTS production_daily (
    id SERIAL PRIMARY KEY,
    well_id INTEGER NOT NULL REFERENCES wells(id),
    date DATE NOT NULL,
    oil_bbl DECIMAL(12, 2),
    gas_mcf DECIMAL(12, 2),
    water_bbl DECIMAL(12, 2),
    gor_scf_bbl DECIMAL(10, 2),
    wct_fraction DECIMAL(5, 4),
    wellhead_pressure_psi DECIMAL(10, 2),
    choke_size_in DECIMAL(5, 2),
    status VARCHAR(20) CHECK (status IN ('flowing', 'shut-in', 'workover'))
);

-- Reservoir pressure table
CREATE TABLE IF NOT EXISTS reservoir_pressure (
    id SERIAL PRIMARY KEY,
    well_id INTEGER NOT NULL REFERENCES wells(id),
    date DATE NOT NULL,
    bhp_psi DECIMAL(10, 2),
    bht_f DECIMAL(8, 2),
    test_type VARCHAR(10) CHECK (test_type IN ('PBU', 'DST', 'RFT'))
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_production_daily_well_date 
    ON production_daily(well_id, date);

CREATE INDEX IF NOT EXISTS idx_wells_field_id 
    ON wells(field_id);

CREATE INDEX IF NOT EXISTS idx_reservoir_pressure_well_date 
    ON reservoir_pressure(well_id, date);

-- Comments for documentation
COMMENT ON TABLE fields IS 'Oil and gas fields with basin and operator information';
COMMENT ON TABLE wells IS 'Wells with type, completion details and geographic location';
COMMENT ON TABLE production_daily IS 'Daily production data including oil, gas, water and operational parameters';
COMMENT ON TABLE reservoir_pressure IS 'Reservoir pressure and temperature test data';
