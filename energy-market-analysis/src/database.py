"""SQLite loading and query helpers."""
from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from .config import DB_PATH, PROJECT_ROOT, REGIONS
from .data_pipeline import CleaningResult


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def build_database(cleaned: CleaningResult, db_path: Path = DB_PATH) -> None:
    schema = (PROJECT_ROOT / "sql" / "schema.sql").read_text(encoding="utf-8")
    with connect(db_path) as conn:
        conn.executescript(schema)
        regions = pd.DataFrame(
            [
                {"region_code": code, "region_name": meta["name"], "timezone": meta["timezone"]}
                for code, meta in REGIONS.items()
            ]
        )
        regions.to_sql("regions", conn, if_exists="append", index=False)
        cleaned.frames["prices"].to_sql("day_ahead_price", conn, if_exists="append", index=False)
        cleaned.frames["loads"].to_sql("load_actual", conn, if_exists="append", index=False)
        cleaned.frames["forecasts"].to_sql("load_forecast", conn, if_exists="append", index=False)
        cleaned.frames["generation"].to_sql("generation", conn, if_exists="append", index=False)
        conn.commit()


def query_df(sql: str, params: tuple | dict | None = None, db_path: Path = DB_PATH) -> pd.DataFrame:
    with connect(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=params)
