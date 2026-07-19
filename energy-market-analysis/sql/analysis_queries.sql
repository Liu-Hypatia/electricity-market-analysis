-- 01. 每个区域的数据覆盖范围
SELECT region_code, MIN(timestamp) AS start_time, MAX(timestamp) AS end_time, COUNT(*) AS hours
FROM day_ahead_price GROUP BY region_code;

-- 02. 区域平均日前电价
SELECT region_code, ROUND(AVG(day_ahead_price_eur_mwh),2) AS avg_price
FROM day_ahead_price GROUP BY region_code ORDER BY avg_price DESC;

-- 03. 区域峰谷价差
SELECT region_code,
       ROUND(MAX(day_ahead_price_eur_mwh)-MIN(day_ahead_price_eur_mwh),2) AS peak_valley_spread
FROM day_ahead_price GROUP BY region_code;

-- 04. 负电价小时数
SELECT region_code, COUNT(*) AS negative_price_hours
FROM day_ahead_price WHERE day_ahead_price_eur_mwh < 0 GROUP BY region_code;

-- 05. 月均电价
SELECT substr(timestamp,1,7) AS month, region_code,
       ROUND(AVG(day_ahead_price_eur_mwh),2) AS avg_price
FROM day_ahead_price GROUP BY month,region_code ORDER BY month,region_code;

-- 06. 月度电价环比（CTE + LAG）
WITH monthly AS (
  SELECT substr(timestamp,1,7) AS month, region_code,
         AVG(day_ahead_price_eur_mwh) AS avg_price
  FROM day_ahead_price GROUP BY month,region_code
)
SELECT month, region_code, ROUND(avg_price,2) AS avg_price,
       ROUND(100.0*(avg_price-LAG(avg_price) OVER(PARTITION BY region_code ORDER BY month))
             /NULLIF(LAG(avg_price) OVER(PARTITION BY region_code ORDER BY month),0),2) AS mom_pct
FROM monthly;

-- 07. 工作日与周末平均电价
SELECT region_code,
       CASE WHEN CAST(strftime('%w',timestamp) AS INTEGER) IN (0,6) THEN 'Weekend' ELSE 'Weekday' END AS day_type,
       ROUND(AVG(day_ahead_price_eur_mwh),2) AS avg_price
FROM day_ahead_price GROUP BY region_code,day_type;

-- 08. 峰谷时段平均电价
SELECT region_code,
       CASE WHEN CAST(strftime('%H',timestamp) AS INTEGER) BETWEEN 8 AND 21 THEN 'Peak' ELSE 'Off-peak' END AS period,
       ROUND(AVG(day_ahead_price_eur_mwh),2) AS avg_price
FROM day_ahead_price GROUP BY region_code,period;

-- 09. 区域平均与最大负荷
SELECT region_code, ROUND(AVG(actual_load_mw),2) AS avg_load,
       ROUND(MAX(actual_load_mw),2) AS peak_load
FROM load_actual GROUP BY region_code;

-- 10. 每月最大负荷及排名
WITH monthly_peak AS (
  SELECT substr(timestamp,1,7) AS month, region_code, MAX(actual_load_mw) AS peak_load
  FROM load_actual GROUP BY month,region_code
)
SELECT *, RANK() OVER(PARTITION BY region_code ORDER BY peak_load DESC) AS peak_rank
FROM monthly_peak;

-- 11. 负荷预测 MAE / MAPE
SELECT a.region_code,
       ROUND(AVG(ABS(a.actual_load_mw-f.forecast_load_mw)),2) AS mae_mw,
       ROUND(AVG(ABS(a.actual_load_mw-f.forecast_load_mw)/NULLIF(a.actual_load_mw,0))*100,2) AS mape_pct
FROM load_actual a JOIN load_forecast f USING(timestamp,region_code)
GROUP BY a.region_code;

-- 12. 每月负荷预测 MAPE
SELECT substr(a.timestamp,1,7) AS month, a.region_code,
       ROUND(AVG(ABS(a.actual_load_mw-f.forecast_load_mw)/NULLIF(a.actual_load_mw,0))*100,2) AS mape_pct
FROM load_actual a JOIN load_forecast f USING(timestamp,region_code)
GROUP BY month,a.region_code;

-- 13. 预测偏差最大的20个小时
SELECT a.timestamp,a.region_code,a.actual_load_mw,f.forecast_load_mw,
       ROUND(ABS(a.actual_load_mw-f.forecast_load_mw),2) AS abs_error_mw
FROM load_actual a JOIN load_forecast f USING(timestamp,region_code)
ORDER BY abs_error_mw DESC LIMIT 20;

-- 14. 各类型总发电量
SELECT region_code,generation_type,ROUND(SUM(generation_mw),2) AS total_mwh
FROM generation GROUP BY region_code,generation_type ORDER BY region_code,total_mwh DESC;

-- 15. 各区域可再生能源占比
SELECT region_code,
       ROUND(100.0*SUM(CASE WHEN generation_type IN ('Solar','Wind Onshore','Wind Offshore','Hydro','Biomass')
                            THEN generation_mw ELSE 0 END)/SUM(generation_mw),2) AS renewable_share_pct
FROM generation GROUP BY region_code;

-- 16. 月度可再生能源占比
SELECT substr(timestamp,1,7) AS month, region_code,
       ROUND(100.0*SUM(CASE WHEN generation_type IN ('Solar','Wind Onshore','Wind Offshore','Hydro','Biomass')
                            THEN generation_mw ELSE 0 END)/SUM(generation_mw),2) AS renewable_share_pct
FROM generation GROUP BY month,region_code;

-- 17. 各区域光伏平均出力曲线
SELECT region_code,CAST(strftime('%H',timestamp) AS INTEGER) AS hour,
       ROUND(AVG(generation_mw),2) AS avg_solar_mw
FROM generation WHERE generation_type='Solar'
GROUP BY region_code,hour ORDER BY region_code,hour;

-- 18. 风光发电量排名
SELECT region_code,generation_type,ROUND(SUM(generation_mw),2) AS total_mwh,
       RANK() OVER(PARTITION BY region_code ORDER BY SUM(generation_mw) DESC) AS gen_rank
FROM generation WHERE generation_type IN ('Solar','Wind Onshore','Wind Offshore')
GROUP BY region_code,generation_type;

-- 19. 电价与负荷日均宽表
SELECT substr(p.timestamp,1,10) AS date,p.region_code,
       ROUND(AVG(p.day_ahead_price_eur_mwh),2) AS avg_price,
       ROUND(AVG(l.actual_load_mw),2) AS avg_load
FROM day_ahead_price p JOIN load_actual l USING(timestamp,region_code)
GROUP BY date,p.region_code;

-- 20. 高价小时对应的负荷与新能源出力
WITH renewable AS (
  SELECT timestamp,region_code,SUM(generation_mw) AS renewable_mw
  FROM generation
  WHERE generation_type IN ('Solar','Wind Onshore','Wind Offshore','Hydro','Biomass')
  GROUP BY timestamp,region_code
), ranked AS (
  SELECT p.*,NTILE(10) OVER(PARTITION BY p.region_code ORDER BY p.day_ahead_price_eur_mwh) AS price_decile
  FROM day_ahead_price p
)
SELECT r.region_code,ROUND(AVG(r.day_ahead_price_eur_mwh),2) AS avg_price,
       ROUND(AVG(l.actual_load_mw),2) AS avg_load,
       ROUND(AVG(g.renewable_mw),2) AS avg_renewable
FROM ranked r JOIN load_actual l USING(timestamp,region_code)
JOIN renewable g USING(timestamp,region_code)
WHERE r.price_decile=10 GROUP BY r.region_code;

-- 21. 低价小时对应新能源出力
WITH renewable AS (
  SELECT timestamp,region_code,SUM(generation_mw) AS renewable_mw
  FROM generation
  WHERE generation_type IN ('Solar','Wind Onshore','Wind Offshore','Hydro','Biomass')
  GROUP BY timestamp,region_code
), ranked AS (
  SELECT p.*,NTILE(10) OVER(PARTITION BY p.region_code ORDER BY p.day_ahead_price_eur_mwh) AS price_decile
  FROM day_ahead_price p
)
SELECT r.region_code,ROUND(AVG(r.day_ahead_price_eur_mwh),2) AS avg_price,
       ROUND(AVG(g.renewable_mw),2) AS avg_renewable
FROM ranked r JOIN renewable g USING(timestamp,region_code)
WHERE r.price_decile=1 GROUP BY r.region_code;

-- 22. 每个区域电价最高的5个小时
WITH ranked AS (
  SELECT *,ROW_NUMBER() OVER(PARTITION BY region_code ORDER BY day_ahead_price_eur_mwh DESC) AS rn
  FROM day_ahead_price
)
SELECT timestamp,region_code,day_ahead_price_eur_mwh FROM ranked WHERE rn<=5;

-- 23. 连续小时电价变化（LAG）
SELECT timestamp,region_code,day_ahead_price_eur_mwh,
       ROUND(day_ahead_price_eur_mwh-LAG(day_ahead_price_eur_mwh)
             OVER(PARTITION BY region_code ORDER BY timestamp),2) AS hourly_change
FROM day_ahead_price;

-- 24. 7日滚动平均电价
SELECT timestamp,region_code,day_ahead_price_eur_mwh,
       ROUND(AVG(day_ahead_price_eur_mwh) OVER(
         PARTITION BY region_code ORDER BY timestamp ROWS BETWEEN 167 PRECEDING AND CURRENT ROW),2) AS rolling_7d_avg
FROM day_ahead_price;

-- 25. 综合区域指标宽表
WITH price AS (
 SELECT region_code,AVG(day_ahead_price_eur_mwh) avg_price,
        MAX(day_ahead_price_eur_mwh)-MIN(day_ahead_price_eur_mwh) spread
 FROM day_ahead_price GROUP BY region_code
), load AS (
 SELECT a.region_code,AVG(a.actual_load_mw) avg_load,
        AVG(ABS(a.actual_load_mw-f.forecast_load_mw)/NULLIF(a.actual_load_mw,0))*100 mape
 FROM load_actual a JOIN load_forecast f USING(timestamp,region_code)
 GROUP BY a.region_code
), renewable AS (
 SELECT region_code,100.0*SUM(CASE WHEN generation_type IN ('Solar','Wind Onshore','Wind Offshore','Hydro','Biomass')
                                    THEN generation_mw ELSE 0 END)/SUM(generation_mw) share
 FROM generation GROUP BY region_code
)
SELECT r.region_name,ROUND(p.avg_price,2) avg_price,ROUND(p.spread,2) price_spread,
       ROUND(l.avg_load,2) avg_load,ROUND(l.mape,2) forecast_mape,
       ROUND(g.share,2) renewable_share
FROM regions r JOIN price p USING(region_code)
JOIN load l USING(region_code) JOIN renewable g USING(region_code);
