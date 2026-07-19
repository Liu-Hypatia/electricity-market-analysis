"""Reusable SQL metrics for the dashboard and report."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .config import DB_PATH
from .database import query_df

RENEWABLE_TYPES = ("Solar", "Wind Onshore", "Wind Offshore", "Hydro", "Biomass")


def overview(region_codes: list[str], start: str, end: str, db_path: Path = DB_PATH) -> pd.DataFrame:
    placeholders = ",".join("?" for _ in region_codes)
    sql = f"""
    WITH price_stats AS (
        SELECT region_code,
               AVG(day_ahead_price_eur_mwh) AS avg_price,
               MAX(day_ahead_price_eur_mwh) - MIN(day_ahead_price_eur_mwh) AS price_range
        FROM day_ahead_price
        WHERE region_code IN ({placeholders}) AND timestamp BETWEEN ? AND ?
        GROUP BY region_code
    ), load_stats AS (
        SELECT a.region_code,
               AVG(a.actual_load_mw) AS avg_load,
               MAX(a.actual_load_mw) AS peak_load,
               AVG(ABS(a.actual_load_mw - f.forecast_load_mw) / NULLIF(a.actual_load_mw,0)) * 100 AS forecast_mape
        FROM load_actual a
        JOIN load_forecast f USING(timestamp, region_code)
        WHERE a.region_code IN ({placeholders}) AND a.timestamp BETWEEN ? AND ?
        GROUP BY a.region_code
    ), gen_stats AS (
        SELECT region_code,
               100.0 * SUM(CASE WHEN generation_type IN ('Solar','Wind Onshore','Wind Offshore','Hydro','Biomass') THEN generation_mw ELSE 0 END)
               / NULLIF(SUM(generation_mw), 0) AS renewable_share
        FROM generation
        WHERE region_code IN ({placeholders}) AND timestamp BETWEEN ? AND ?
        GROUP BY region_code
    )
    SELECT r.region_code, r.region_name, p.avg_price, p.price_range,
           l.avg_load, l.peak_load, l.forecast_mape, g.renewable_share
    FROM regions r
    JOIN price_stats p USING(region_code)
    JOIN load_stats l USING(region_code)
    JOIN gen_stats g USING(region_code)
    ORDER BY r.region_code
    """
    params = tuple(region_codes) + (start, end) + tuple(region_codes) + (start, end) + tuple(region_codes) + (start, end)
    return query_df(sql, params, db_path)


def time_series(region_codes: list[str], start: str, end: str, db_path: Path = DB_PATH) -> pd.DataFrame:
    placeholders = ",".join("?" for _ in region_codes)
    sql = f"""
    SELECT p.timestamp, p.region_code, p.day_ahead_price_eur_mwh,
           a.actual_load_mw, f.forecast_load_mw
    FROM day_ahead_price p
    JOIN load_actual a USING(timestamp, region_code)
    JOIN load_forecast f USING(timestamp, region_code)
    WHERE p.region_code IN ({placeholders}) AND p.timestamp BETWEEN ? AND ?
    ORDER BY p.timestamp, p.region_code
    """
    df = query_df(sql, tuple(region_codes) + (start, end), db_path)
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True)
    return df


def generation_mix(region_codes: list[str], start: str, end: str, db_path: Path = DB_PATH) -> pd.DataFrame:
    placeholders = ",".join("?" for _ in region_codes)
    sql = f"""
    SELECT region_code, generation_type, AVG(generation_mw) AS avg_generation_mw,
           SUM(generation_mw) AS total_generation_mwh
    FROM generation
    WHERE region_code IN ({placeholders}) AND timestamp BETWEEN ? AND ?
    GROUP BY region_code, generation_type
    ORDER BY region_code, total_generation_mwh DESC
    """
    return query_df(sql, tuple(region_codes) + (start, end), db_path)


def monthly_summary(region_codes: list[str], start: str, end: str, db_path: Path = DB_PATH) -> pd.DataFrame:
    placeholders = ",".join("?" for _ in region_codes)
    sql = f"""
    WITH monthly AS (
        SELECT substr(p.timestamp, 1, 7) AS month,
               p.region_code,
               AVG(p.day_ahead_price_eur_mwh) AS avg_price,
               AVG(a.actual_load_mw) AS avg_load,
               AVG(ABS(a.actual_load_mw-f.forecast_load_mw)/NULLIF(a.actual_load_mw,0))*100 AS forecast_mape
        FROM day_ahead_price p
        JOIN load_actual a USING(timestamp,region_code)
        JOIN load_forecast f USING(timestamp,region_code)
        WHERE p.region_code IN ({placeholders}) AND p.timestamp BETWEEN ? AND ?
        GROUP BY month, p.region_code
    )
    SELECT *,
           100.0 * (avg_price - LAG(avg_price) OVER(PARTITION BY region_code ORDER BY month))
           / NULLIF(LAG(avg_price) OVER(PARTITION BY region_code ORDER BY month),0) AS price_mom_pct
    FROM monthly
    ORDER BY month, region_code
    """
    return query_df(sql, tuple(region_codes) + (start, end), db_path)
