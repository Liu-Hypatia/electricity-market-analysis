from __future__ import annotations

from io import BytesIO

import pandas as pd
import plotly.express as px
import streamlit as st

from src.config import DB_PATH, QUALITY_REPORT_PATH, REGIONS
from src.metrics import generation_mix, monthly_summary, overview, time_series

st.set_page_config(page_title="Electricity Market Data Dashboard", page_icon="⚡", layout="wide")

st.title("⚡ 电力市场公开披露数据采集与分析平台")
st.caption("Demo dataset: DE-LU & France, 2025-01-01 to 2025-06-30. Synthetic data for portfolio demonstration.")

if not DB_PATH.exists():
    st.error("数据库尚未生成，请先运行：python -m src.build_project")
    st.stop()

with st.sidebar:
    st.header("筛选条件")
    regions = st.multiselect(
        "市场区域",
        options=list(REGIONS),
        default=list(REGIONS),
        format_func=lambda x: f"{x} · {REGIONS[x]['name']}",
    )
    start_date = st.date_input("开始日期", value=pd.Timestamp("2025-01-01").date())
    end_date = st.date_input("结束日期", value=pd.Timestamp("2025-06-30").date())
    page = st.radio("分析模块", ["市场概览", "区域与月度对比", "发电结构", "数据质量"])

if not regions:
    st.warning("请至少选择一个区域。")
    st.stop()
start = f"{start_date} 00:00:00"
end = f"{end_date} 23:59:59"

@st.cache_data(show_spinner=False)
def load_overview(selected, s, e):
    return overview(list(selected), s, e)

@st.cache_data(show_spinner=False)
def load_timeseries(selected, s, e):
    return time_series(list(selected), s, e)

@st.cache_data(show_spinner=False)
def load_generation(selected, s, e):
    return generation_mix(list(selected), s, e)

@st.cache_data(show_spinner=False)
def load_monthly(selected, s, e):
    return monthly_summary(list(selected), s, e)

summary = load_overview(tuple(regions), start, end)
series = load_timeseries(tuple(regions), start, end)

if page == "市场概览":
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("平均日前电价", f"{summary.avg_price.mean():.1f} €/MWh")
    c2.metric("平均系统负荷", f"{summary.avg_load.mean()/1000:.1f} GW")
    c3.metric("负荷预测 MAPE", f"{summary.forecast_mape.mean():.2f}%")
    c4.metric("平均可再生能源占比", f"{summary.renewable_share.mean():.1f}%")

    hourly = series.set_index("timestamp").groupby("region_code").resample("D").agg(
        day_ahead_price_eur_mwh=("day_ahead_price_eur_mwh", "mean"),
        actual_load_mw=("actual_load_mw", "mean"),
        forecast_load_mw=("forecast_load_mw", "mean"),
    ).reset_index()
    st.plotly_chart(px.line(hourly, x="timestamp", y="day_ahead_price_eur_mwh", color="region_code", title="日均日前电价"), use_container_width=True)
    st.plotly_chart(px.line(hourly, x="timestamp", y=["actual_load_mw", "forecast_load_mw"], facet_row="region_code", title="实际负荷与日前预测"), use_container_width=True)
    st.dataframe(summary.round(2), use_container_width=True, hide_index=True)

elif page == "区域与月度对比":
    monthly = load_monthly(tuple(regions), start, end)
    left, right = st.columns(2)
    left.plotly_chart(px.bar(monthly, x="month", y="avg_price", color="region_code", barmode="group", title="月均日前电价"), use_container_width=True)
    right.plotly_chart(px.line(monthly, x="month", y="forecast_mape", color="region_code", markers=True, title="月度负荷预测误差"), use_container_width=True)
    st.plotly_chart(px.bar(summary, x="region_name", y=["avg_price", "renewable_share"], barmode="group", title="区域核心指标对比"), use_container_width=True)
    st.dataframe(monthly.round(2), use_container_width=True, hide_index=True)

elif page == "发电结构":
    mix = load_generation(tuple(regions), start, end)
    st.plotly_chart(px.bar(mix, x="region_code", y="total_generation_mwh", color="generation_type", title="累计发电结构", barmode="stack"), use_container_width=True)
    st.plotly_chart(px.bar(mix, x="generation_type", y="avg_generation_mw", color="region_code", barmode="group", title="各类型平均出力"), use_container_width=True)
    st.dataframe(mix.round(2), use_container_width=True, hide_index=True)

else:
    quality = pd.read_csv(QUALITY_REPORT_PATH) if QUALITY_REPORT_PATH.exists() else pd.DataFrame()
    st.subheader("数据质量处理结果")
    if quality.empty:
        st.info("暂无质量报告。")
    else:
        st.dataframe(quality, use_container_width=True, hide_index=True)
        st.plotly_chart(px.bar(quality, x="table_name", y="count", color="issue_type", barmode="group", title="数据质量问题分布"), use_container_width=True)
    st.info("原始演示数据中人为注入 1,200 个缺失、异常或重复问题，用于展示数据治理流程。")

st.divider()
st.subheader("导出当前筛选结果")
buffer = BytesIO()
with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
    summary.to_excel(writer, sheet_name="overview", index=False)
    series.to_excel(writer, sheet_name="time_series", index=False)
st.download_button(
    "下载 Excel 分析结果",
    data=buffer.getvalue(),
    file_name=f"electricity_market_{start_date}_{end_date}.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
)
