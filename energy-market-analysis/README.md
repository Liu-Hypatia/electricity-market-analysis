# Electricity Market Data Analysis Platform

一个面向电力交易 SaaS 数据支持岗位的可复现作品集项目。项目参考开源仓库 `SaM-92/energy-data-entsoe` 的上传、清洗、趋势分析与交互式可视化思路，在此基础上加入了：

- 两个欧洲电力市场、连续六个月的小时级演示数据；
- SQLite 规范化数据模型；
- 25 组 SQL 业务分析查询；
- 电价、负荷预测和新能源结构指标；
- Streamlit + Plotly 交互式看板；
- Excel 导出、数据字典和数据质量报告；
- 可选的 ENTSO-E 真实数据下载脚本。

> 默认数据为固定随机种子生成的模拟数据，用于展示工程流程和 SQL 能力，不代表真实市场数值。

## 项目数据规模

- 区域：德国—卢森堡（DE_LU）、法国（FR）
- 时间：2025-01-01 至 2025-06-30，小时级
- 日前电价：8,688 条
- 实际负荷：8,688 条
- 负荷预测：8,688 条
- 8 类发电结构：69,504 条
- 清洗后事实记录：95,568 条
- 人为注入并治理的数据质量问题：1,200 个
- 核心数据表：5 张
- SQL 分析示例：25 组
- 核心指标：8 个以上
- 看板模块：4 个

## 目录结构

```text
energy-market-analysis/
├── app.py
├── data/
│   ├── raw/
│   └── processed/
├── docs/
├── outputs/
├── sql/
│   ├── schema.sql
│   └── analysis_queries.sql
├── src/
│   ├── build_project.py
│   ├── data_pipeline.py
│   ├── database.py
│   ├── entsoe_fetch.py
│   ├── generate_demo_data.py
│   └── metrics.py
└── tests/
```

## 快速运行

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m src.build_project
streamlit run app.py
```

运行测试：

```bash
pytest -q
```

## 使用真实 ENTSO-E 数据

1. 在 ENTSO-E Transparency Platform 申请 API Token。
2. 安装依赖并设置环境变量：

```bash
# Windows PowerShell
$env:ENTSOE_API_KEY="your_token"
# macOS/Linux
export ENTSOE_API_KEY="your_token"
```

3. 下载数据：

```bash
python -m src.entsoe_fetch --zones DE_LU FR --start 2025-01-01 --end 2025-07-01
```

4. 核查真实数据字段及发电类型映射，再运行清洗和入库流程。真实接口可能因区域、时间跨度和缺失数据返回不同结构，必须进行人工验证。

## 主要分析指标

- 平均日前电价
- 峰谷价差
- 负电价小时数
- 平均/最大系统负荷
- 负荷预测 MAE 与 MAPE
- 可再生能源占比
- 风电、光伏占比
- 月度电价环比

## 参考项目

- ENTSO-E Data Analysis Tool: `https://github.com/SaM-92/energy-data-entsoe`
- entsoe-py: `https://github.com/EnergieID/entsoe-py`

本仓库为独立复现与扩展，没有复制原仓库源代码。
