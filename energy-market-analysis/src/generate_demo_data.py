"""Generate a reproducible six-month synthetic ENTSO-E style dataset.

The demo intentionally injects data-quality issues into raw CSV files. The
cleaning pipeline removes/fixes those issues and loads a normalized SQLite DB.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from .config import GENERATION_TYPES, RAW_DIR, REGIONS


@dataclass(frozen=True)
class GenerationConfig:
    start: str = "2025-01-01"
    end: str = "2025-07-01"  # exclusive
    seed: int = 202506
    quality_issues: int = 1200


def _time_features(index: pd.DatetimeIndex) -> pd.DataFrame:
    hour = index.hour.to_numpy()
    dayofweek = index.dayofweek.to_numpy()
    dayofyear = index.dayofyear.to_numpy()
    return pd.DataFrame(
        {
            "timestamp": index,
            "hour": hour,
            "dayofweek": dayofweek,
            "dayofyear": dayofyear,
            "daily": np.sin(2 * np.pi * (hour - 7) / 24),
            "daily2": np.sin(4 * np.pi * (hour - 7) / 24),
            "season": np.cos(2 * np.pi * (dayofyear - 15) / 365.25),
            "is_weekend": (dayofweek >= 5).astype(int),
        }
    )


def _build_region(region: str, index: pd.DatetimeIndex, rng: np.random.Generator):
    f = _time_features(index)
    n = len(index)
    params = {
        "DE_LU": {"base_load": 54_000, "daily_amp": 8_000, "price_base": 74, "nuclear": 6_000},
        "FR": {"base_load": 49_000, "daily_amp": 7_200, "price_base": 69, "nuclear": 30_000},
    }[region]

    temperature_proxy = 8 - 10 * f["season"].to_numpy() + rng.normal(0, 2.5, n)
    heating = np.maximum(12 - temperature_proxy, 0) * (700 if region == "FR" else 450)
    weekday_factor = 1 - 0.07 * f["is_weekend"].to_numpy()
    load = (
        params["base_load"]
        + params["daily_amp"] * (0.62 * f["daily"].to_numpy() + 0.24 * f["daily2"].to_numpy())
        + heating
        + 1_800 * f["season"].to_numpy()
    ) * weekday_factor + rng.normal(0, 950, n)
    load = np.clip(load, 25_000, None)

    forecast_bias = 180 if region == "DE_LU" else -120
    forecast = load + forecast_bias + rng.normal(0, 950, n)

    daylight = np.clip(np.sin(np.pi * (f["hour"].to_numpy() - 6) / 13), 0, None)
    summer_factor = 0.75 + 0.35 * (1 - f["season"].to_numpy())
    solar = (17_000 if region == "DE_LU" else 12_500) * daylight * summer_factor
    solar *= np.clip(rng.normal(0.88, 0.18, n), 0.15, 1.15)

    wind_onshore = (12_000 if region == "DE_LU" else 8_500) * np.clip(
        0.48 + 0.22 * np.sin(2 * np.pi * f["dayofyear"].to_numpy() / 9) + rng.normal(0, 0.18, n),
        0.03,
        1.0,
    )
    wind_offshore = (6_200 if region == "DE_LU" else 1_200) * np.clip(
        0.58 + 0.18 * np.cos(2 * np.pi * f["dayofyear"].to_numpy() / 13) + rng.normal(0, 0.12, n),
        0.05,
        1.0,
    )
    hydro = (3_000 if region == "DE_LU" else 7_000) * np.clip(
        0.58 + 0.18 * np.sin(2 * np.pi * (f["dayofyear"].to_numpy() - 50) / 365.25) + rng.normal(0, 0.05, n),
        0.25,
        0.95,
    )
    biomass = np.full(n, 4_200 if region == "DE_LU" else 1_300) + rng.normal(0, 110, n)
    nuclear = np.full(n, params["nuclear"]) + rng.normal(0, 450 if region == "FR" else 250, n)
    if region == "FR":
        # planned maintenance in spring
        maintenance = ((index.month >= 4) & (index.month <= 5)).astype(float)
        nuclear -= maintenance * 3_200
    nuclear = np.clip(nuclear, 0, None)

    fixed_supply = solar + wind_onshore + wind_offshore + hydro + biomass + nuclear
    residual = np.maximum(load - fixed_supply, 0)
    gas = residual * (0.58 if region == "DE_LU" else 0.78) + rng.normal(0, 350, n)
    coal = residual - gas + rng.normal(0, 250, n)
    gas = np.clip(gas, 0, None)
    coal = np.clip(coal, 0, None)

    renewable = solar + wind_onshore + wind_offshore + hydro + biomass
    scarcity = (load - renewable - nuclear) / 1_000
    price = (
        params["price_base"]
        + 1.35 * scarcity
        + 5 * f["daily"].to_numpy()
        + rng.normal(0, 7.5, n)
    )
    # occasional negative prices during high renewable / low-load hours
    price -= np.where((renewable > np.quantile(renewable, 0.93)) & (load < np.quantile(load, 0.25)), 65, 0)
    price = np.clip(price, -90, 310)

    prices = pd.DataFrame({"timestamp": index, "region_code": region, "day_ahead_price_eur_mwh": price.round(2)})
    loads = pd.DataFrame({"timestamp": index, "region_code": region, "actual_load_mw": load.round(2)})
    forecasts = pd.DataFrame({"timestamp": index, "region_code": region, "forecast_load_mw": forecast.round(2)})

    generation_arrays = {
        "Solar": solar,
        "Wind Onshore": wind_onshore,
        "Wind Offshore": wind_offshore,
        "Nuclear": nuclear,
        "Natural Gas": gas,
        "Coal": coal,
        "Hydro": hydro,
        "Biomass": biomass,
    }
    generation = pd.concat(
        [
            pd.DataFrame(
                {
                    "timestamp": index,
                    "region_code": region,
                    "generation_type": gen_type,
                    "generation_mw": values.round(2),
                }
            )
            for gen_type, values in generation_arrays.items()
        ],
        ignore_index=True,
    )
    return prices, loads, forecasts, generation


def _inject_issues(
    frames: dict[str, pd.DataFrame], total_issues: int, rng: np.random.Generator
) -> tuple[dict[str, pd.DataFrame], pd.DataFrame]:
    # Exactly 1,200 issue events: 500 missing, 400 outlier, 300 duplicate.
    issue_plan = {"missing": 500, "outlier": 400, "duplicate": 300}
    if total_issues != sum(issue_plan.values()):
        scale = total_issues / sum(issue_plan.values())
        issue_plan = {k: int(v * scale) for k, v in issue_plan.items()}
        issue_plan["duplicate"] += total_issues - sum(issue_plan.values())

    work = {k: v.copy() for k, v in frames.items()}
    log_rows: list[dict[str, object]] = []
    eligible = ["prices", "loads", "forecasts", "generation"]
    value_col = {
        "prices": "day_ahead_price_eur_mwh",
        "loads": "actual_load_mw",
        "forecasts": "forecast_load_mw",
        "generation": "generation_mw",
    }

    for issue_type, count in issue_plan.items():
        allocations = {name: count // len(eligible) for name in eligible}
        for name in eligible[: count % len(eligible)]:
            allocations[name] += 1
        for name, n_issues in allocations.items():
            df = work[name]
            indices = rng.choice(df.index.to_numpy(), size=n_issues, replace=False)
            if issue_type == "missing":
                df.loc[indices, value_col[name]] = np.nan
            elif issue_type == "outlier":
                df.loc[indices, value_col[name]] = 1_000_000.0 + rng.normal(0, 100, n_issues)
            elif issue_type == "duplicate":
                duplicated = df.loc[indices].copy()
                work[name] = pd.concat([df, duplicated], ignore_index=True)
            for idx in indices:
                log_rows.append({"table_name": name, "issue_type": issue_type, "source_row": int(idx)})
    return work, pd.DataFrame(log_rows)


def generate(config: GenerationConfig = GenerationConfig(), output_dir: Path = RAW_DIR) -> dict[str, int]:
    output_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(config.seed)
    index = pd.date_range(config.start, config.end, freq="h", inclusive="left", tz="UTC")

    output_parts: dict[str, list[pd.DataFrame]] = {k: [] for k in ["prices", "loads", "forecasts", "generation"]}
    for region in REGIONS:
        p, l, f, g = _build_region(region, index, rng)
        for name, df in zip(output_parts, [p, l, f, g]):
            output_parts[name].append(df)
    frames = {name: pd.concat(parts, ignore_index=True) for name, parts in output_parts.items()}
    dirty_frames, issue_log = _inject_issues(frames, config.quality_issues, rng)

    for name, df in dirty_frames.items():
        df.to_csv(output_dir / f"{name}_raw.csv", index=False)
    issue_log.to_csv(output_dir / "injected_quality_issues.csv", index=False)

    counts = {name: len(df) for name, df in dirty_frames.items()}
    counts["clean_expected_total"] = sum(len(df) for df in frames.values())
    counts["raw_total"] = sum(len(df) for df in dirty_frames.values())
    counts["quality_issues"] = len(issue_log)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate synthetic electricity market demo data")
    parser.add_argument("--start", default="2025-01-01")
    parser.add_argument("--end", default="2025-07-01")
    parser.add_argument("--seed", type=int, default=202506)
    args = parser.parse_args()
    counts = generate(GenerationConfig(start=args.start, end=args.end, seed=args.seed))
    for key, value in counts.items():
        print(f"{key}: {value:,}")


if __name__ == "__main__":
    main()
