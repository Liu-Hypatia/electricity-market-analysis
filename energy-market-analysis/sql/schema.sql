PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS generation;
DROP TABLE IF EXISTS load_forecast;
DROP TABLE IF EXISTS load_actual;
DROP TABLE IF EXISTS day_ahead_price;
DROP TABLE IF EXISTS regions;

CREATE TABLE regions (
    region_code TEXT PRIMARY KEY,
    region_name TEXT NOT NULL,
    timezone TEXT NOT NULL
);

CREATE TABLE day_ahead_price (
    timestamp TEXT NOT NULL,
    region_code TEXT NOT NULL,
    day_ahead_price_eur_mwh REAL NOT NULL,
    PRIMARY KEY (timestamp, region_code),
    FOREIGN KEY (region_code) REFERENCES regions(region_code)
);

CREATE TABLE load_actual (
    timestamp TEXT NOT NULL,
    region_code TEXT NOT NULL,
    actual_load_mw REAL NOT NULL,
    PRIMARY KEY (timestamp, region_code),
    FOREIGN KEY (region_code) REFERENCES regions(region_code)
);

CREATE TABLE load_forecast (
    timestamp TEXT NOT NULL,
    region_code TEXT NOT NULL,
    forecast_load_mw REAL NOT NULL,
    PRIMARY KEY (timestamp, region_code),
    FOREIGN KEY (region_code) REFERENCES regions(region_code)
);

CREATE TABLE generation (
    timestamp TEXT NOT NULL,
    region_code TEXT NOT NULL,
    generation_type TEXT NOT NULL,
    generation_mw REAL NOT NULL,
    PRIMARY KEY (timestamp, region_code, generation_type),
    FOREIGN KEY (region_code) REFERENCES regions(region_code)
);

CREATE INDEX idx_price_region_time ON day_ahead_price(region_code, timestamp);
CREATE INDEX idx_load_region_time ON load_actual(region_code, timestamp);
CREATE INDEX idx_forecast_region_time ON load_forecast(region_code, timestamp);
CREATE INDEX idx_generation_region_time ON generation(region_code, timestamp);
CREATE INDEX idx_generation_type ON generation(generation_type);
