# 数据字典

## regions

| 字段 | 类型 | 说明 |
|---|---|---|
| region_code | TEXT | ENTSO-E 区域代码，主键 |
| region_name | TEXT | 区域名称 |
| timezone | TEXT | 区域时区 |

## day_ahead_price

| 字段 | 类型 | 说明 |
|---|---|---|
| timestamp | TEXT | UTC 小时时间戳 |
| region_code | TEXT | 区域代码 |
| day_ahead_price_eur_mwh | REAL | 日前电价，EUR/MWh |

## load_actual / load_forecast

| 字段 | 类型 | 说明 |
|---|---|---|
| timestamp | TEXT | UTC 小时时间戳 |
| region_code | TEXT | 区域代码 |
| actual_load_mw | REAL | 实际系统负荷，MW |
| forecast_load_mw | REAL | 日前负荷预测，MW |

## generation

| 字段 | 类型 | 说明 |
|---|---|---|
| timestamp | TEXT | UTC 小时时间戳 |
| region_code | TEXT | 区域代码 |
| generation_type | TEXT | 发电类型 |
| generation_mw | REAL | 小时平均出力，MW |

## 核心指标口径

1. 平均日前电价：筛选期内日前电价算术平均值。
2. 峰谷价差：筛选期内最高电价减最低电价。
3. 负荷预测 MAPE：`AVG(ABS(actual-forecast)/actual) × 100%`。
4. 可再生能源占比：太阳能、陆上风电、海上风电、水电、生物质发电量占全部发电量的比例。
5. 峰时：08:00—21:59；谷时：其余时段。
6. 月度环比：本月平均值相对上月平均值的变化率。
