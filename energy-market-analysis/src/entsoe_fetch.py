"""Optional real-data downloader using entsoe-py.

Requires an ENTSO-E Transparency Platform API token. The downloaded files use
column names compatible with the cleaning/loading workflow, but real ENTSO-E
responses can vary by bidding zone and time period, so validation is required.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import pandas as pd

from .config import RAW_DIR


def _series_to_frame(series: pd.Series, region: str, value_name: str) -> pd.DataFrame:
    series = series.sort_index()
    frame = series.rename(value_name).reset_index()
    frame.columns = ["timestamp", value_name]
    frame["region_code"] = region
    return frame[["timestamp", "region_code", value_name]]


def fetch(api_key: str, zones: list[str], start: str, end: str, output_dir: Path = RAW_DIR) -> None:
    try:
        from entsoe import EntsoePandasClient
    except ImportError as exc:
        raise RuntimeError("Install dependencies first: pip install -r requirements.txt") from exc

    output_dir.mkdir(parents=True, exist_ok=True)
    client = EntsoePandasClient(api_key=api_key)
    start_ts = pd.Timestamp(start, tz="Europe/Brussels")
    end_ts = pd.Timestamp(end, tz="Europe/Brussels")

    all_prices, all_loads, all_forecasts, all_generation = [], [], [], []
    for zone in zones:
        prices = client.query_day_ahead_prices(zone, start=start_ts, end=end_ts)
        loads = client.query_load(zone, start=start_ts, end=end_ts)
        forecasts = client.query_load_forecast(zone, start=start_ts, end=end_ts)
        generation = client.query_generation(zone, start=start_ts, end=end_ts, psr_type=None)

        all_prices.append(_series_to_frame(prices, zone, "day_ahead_price_eur_mwh"))
        all_loads.append(_series_to_frame(loads, zone, "actual_load_mw"))
        all_forecasts.append(_series_to_frame(forecasts, zone, "forecast_load_mw"))

        generation = generation.copy()
        if isinstance(generation.columns, pd.MultiIndex):
            generation.columns = [" - ".join(map(str, col)).strip(" -") for col in generation.columns]
        gen_long = generation.reset_index().melt(id_vars=[generation.index.name or "index"], var_name="generation_type", value_name="generation_mw")
        gen_long = gen_long.rename(columns={generation.index.name or "index": "timestamp"})
        gen_long["region_code"] = zone
        all_generation.append(gen_long[["timestamp", "region_code", "generation_type", "generation_mw"]])

    pd.concat(all_prices, ignore_index=True).to_csv(output_dir / "prices_raw.csv", index=False)
    pd.concat(all_loads, ignore_index=True).to_csv(output_dir / "loads_raw.csv", index=False)
    pd.concat(all_forecasts, ignore_index=True).to_csv(output_dir / "forecasts_raw.csv", index=False)
    pd.concat(all_generation, ignore_index=True).to_csv(output_dir / "generation_raw.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download ENTSO-E market data")
    parser.add_argument("--api-key", default=os.getenv("ENTSOE_API_KEY"))
    parser.add_argument("--zones", nargs="+", default=["DE_LU", "FR"])
    parser.add_argument("--start", required=True, help="YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="YYYY-MM-DD (exclusive)")
    args = parser.parse_args()
    if not args.api_key:
        raise SystemExit("Missing API token. Pass --api-key or set ENTSOE_API_KEY.")
    fetch(args.api_key, args.zones, args.start, args.end)


if __name__ == "__main__":
    main()
