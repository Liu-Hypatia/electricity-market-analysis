"""Export a static HTML preview and an Excel analysis workbook."""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.io as pio

from .config import OUTPUT_DIR, QUALITY_REPORT_PATH
from .metrics import generation_mix, monthly_summary, overview, time_series


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    regions = ["DE_LU", "FR"]
    start = "2025-01-01 00:00:00"
    end = "2025-06-30 23:59:59"
    summary = overview(regions, start, end)
    series = time_series(regions, start, end)
    monthly = monthly_summary(regions, start, end)
    mix = generation_mix(regions, start, end)
    quality = pd.read_csv(QUALITY_REPORT_PATH)

    daily = (
        series.set_index("timestamp")
        .groupby("region_code")
        .resample("D")
        .agg(avg_price=("day_ahead_price_eur_mwh", "mean"), avg_load=("actual_load_mw", "mean"))
        .reset_index()
    )
    figures = [
        px.line(daily, x="timestamp", y="avg_price", color="region_code", title="Daily Average Day-Ahead Price"),
        px.line(daily, x="timestamp", y="avg_load", color="region_code", title="Daily Average Load"),
        px.bar(monthly, x="month", y="forecast_mape", color="region_code", barmode="group", title="Monthly Load Forecast MAPE"),
        px.bar(mix, x="region_code", y="total_generation_mwh", color="generation_type", barmode="stack", title="Generation Mix"),
    ]
    html_parts = [
        "<html><head><meta charset='utf-8'><title>Electricity Market Dashboard Preview</title></head><body>",
        "<h1>Electricity Market Data Analysis Platform</h1>",
        "<p>Static preview based on synthetic ENTSO-E-style data.</p>",
        summary.round(2).to_html(index=False),
    ]
    for i, fig in enumerate(figures):
        html_parts.append(pio.to_html(fig, full_html=False, include_plotlyjs="cdn" if i == 0 else False))
    html_parts.append("</body></html>")
    (OUTPUT_DIR / "dashboard_preview.html").write_text("\n".join(html_parts), encoding="utf-8")

    with pd.ExcelWriter(OUTPUT_DIR / "electricity_market_analysis.xlsx", engine="openpyxl") as writer:
        summary.to_excel(writer, sheet_name="overview", index=False)
        monthly.to_excel(writer, sheet_name="monthly", index=False)
        mix.to_excel(writer, sheet_name="generation_mix", index=False)
        quality.to_excel(writer, sheet_name="quality_report", index=False)
        excel_series = series.copy()
        excel_series["timestamp"] = excel_series["timestamp"].dt.tz_localize(None)
        excel_series.to_excel(writer, sheet_name="hourly_data", index=False)

    print(OUTPUT_DIR / "dashboard_preview.html")
    print(OUTPUT_DIR / "electricity_market_analysis.xlsx")


if __name__ == "__main__":
    main()
