"""Data cleaning and standardisation pipeline."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .config import QUALITY_REPORT_PATH, RAW_DIR


@dataclass
class CleaningResult:
    frames: dict[str, pd.DataFrame]
    quality_report: pd.DataFrame


VALUE_COLUMNS = {
    "prices": "day_ahead_price_eur_mwh",
    "loads": "actual_load_mw",
    "forecasts": "forecast_load_mw",
    "generation": "generation_mw",
}
KEY_COLUMNS = {
    "prices": ["timestamp", "region_code"],
    "loads": ["timestamp", "region_code"],
    "forecasts": ["timestamp", "region_code"],
    "generation": ["timestamp", "region_code", "generation_type"],
}


def _outlier_mask(name: str, series: pd.Series) -> pd.Series:
    """Apply transparent business-rule limits to the demo dataset."""
    limits = {
        "prices": (-500.0, 1_000.0),
        "loads": (0.0, 150_000.0),
        "forecasts": (0.0, 150_000.0),
        "generation": (0.0, 150_000.0),
    }
    lower, upper = limits[name]
    return series.notna() & ((series < lower) | (series > upper))


def _clean_one(name: str, df: pd.DataFrame) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    report: list[dict[str, object]] = []
    value_col = VALUE_COLUMNS[name]
    key_cols = KEY_COLUMNS[name]

    df = df.copy()
    df["timestamp"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    invalid_ts = int(df["timestamp"].isna().sum())
    if invalid_ts:
        report.append({"table_name": name, "issue_type": "invalid_timestamp", "count": invalid_ts, "action": "dropped"})
        df = df.dropna(subset=["timestamp"])

    duplicates = int(df.duplicated(key_cols, keep="first").sum())
    if duplicates:
        report.append({"table_name": name, "issue_type": "duplicate", "count": duplicates, "action": "kept first"})
        df = df.drop_duplicates(key_cols, keep="first")

    df[value_col] = pd.to_numeric(df[value_col], errors="coerce")
    missing = int(df[value_col].isna().sum())
    if missing:
        report.append({"table_name": name, "issue_type": "missing", "count": missing, "action": "time interpolation"})
        group_cols = [c for c in key_cols if c != "timestamp"]
        df = df.sort_values(group_cols + ["timestamp"])
        df[value_col] = df.groupby(group_cols, group_keys=False)[value_col].apply(
            lambda s: s.interpolate(limit_direction="both")
        )

    group_cols = [c for c in key_cols if c != "timestamp"]
    outlier_mask = _outlier_mask(name, df[value_col])
    outliers = int(outlier_mask.sum())
    if outliers:
        report.append({"table_name": name, "issue_type": "outlier", "count": outliers, "action": "replaced by rolling median"})
        df = df.sort_values(group_cols + ["timestamp"])
        rolling = df.groupby(group_cols)[value_col].transform(lambda s: s.rolling(25, center=True, min_periods=3).median())
        df.loc[outlier_mask, value_col] = rolling.loc[outlier_mask]

    df[value_col] = df[value_col].round(2)
    df["timestamp"] = df["timestamp"].dt.strftime("%Y-%m-%d %H:%M:%S")
    return df.sort_values(key_cols).reset_index(drop=True), report


def clean_all(raw_dir: Path = RAW_DIR, report_path: Path = QUALITY_REPORT_PATH) -> CleaningResult:
    frames: dict[str, pd.DataFrame] = {}
    reports: list[dict[str, object]] = []
    for name in VALUE_COLUMNS:
        raw_path = raw_dir / f"{name}_raw.csv"
        if not raw_path.exists():
            raise FileNotFoundError(f"Missing raw data: {raw_path}")
        cleaned, report = _clean_one(name, pd.read_csv(raw_path))
        frames[name] = cleaned
        reports.extend(report)
    quality_report = pd.DataFrame(reports)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    quality_report.to_csv(report_path, index=False)
    return CleaningResult(frames=frames, quality_report=quality_report)
