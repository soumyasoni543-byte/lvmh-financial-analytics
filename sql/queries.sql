-- 1) Combine reported and forecast group revenue by year.
SELECT h.year, h.revenue_eur_m AS reported_revenue_eur_m, NULL AS forecast_revenue_eur_m
FROM historical_financials AS h
UNION ALL
SELECT f.year, NULL, f.revenue_eur_m
FROM financial_forecasts AS f
ORDER BY year;

-- 2) CTE plus aggregation: total segment revenue by year and number of segments.
WITH yearly_segments AS (
    SELECT year, SUM(revenue_eur_m) AS segment_revenue_eur_m,
           COUNT(DISTINCT segment) AS segment_count
    FROM segment_revenue
    GROUP BY year
)
SELECT year, segment_revenue_eur_m, segment_count
FROM yearly_segments
ORDER BY year;

-- 3) Window function: segment-level year-over-year growth.
SELECT year, segment, revenue_eur_m,
       revenue_eur_m / NULLIF(LAG(revenue_eur_m) OVER
           (PARTITION BY segment ORDER BY year), 0) - 1 AS yoy_growth
FROM segment_revenue
ORDER BY segment, year;

-- 4) Window function: historical revenue growth.
SELECT year, revenue_eur_m,
       revenue_eur_m / NULLIF(LAG(revenue_eur_m) OVER (ORDER BY year), 0) - 1 AS yoy_growth
FROM historical_financials
ORDER BY year;

-- 5) Financial ratios joined to reported and forecast revenue.
WITH group_revenue AS (
    SELECT year, revenue_eur_m FROM historical_financials
    UNION ALL
    SELECT year, revenue_eur_m FROM financial_forecasts
)
SELECT r.year, r.ratio, r.value, g.revenue_eur_m,
       CASE
           WHEN r.ratio IN (
               'gross_profit_margin',
               'recurring_operating_margin',
               'net_profit_margin',
               'operating_fcf_margin'
           )
           THEN r.value * g.revenue_eur_m
       END AS implied_margin_metric_eur_m
FROM financial_ratios AS r
JOIN group_revenue AS g USING (year)
ORDER BY r.year, r.ratio;

-- 6) Aggregate simulation valuation distribution.
SELECT COUNT(*) AS iterations,
       MIN(value_per_share_eur) AS min_value_eur,
       AVG(value_per_share_eur) AS mean_value_eur,
       MAX(value_per_share_eur) AS max_value_eur
FROM monte_carlo_results;

-- 7) Join the independently sourced lease-payment bridge to workbook history.
SELECT h.year,
       h.operating_free_cash_flow_eur_m AS workbook_reported_fcf_eur_m,
       r.net_cash_from_operating_activities_eur_m,
       r.operating_investments_eur_m,
       r.lease_liability_repayments_eur_m,
       r.calculated_operating_fcf_eur_m,
       r.difference_eur_m
FROM official_fcf_reconciliation AS r
JOIN historical_financials AS h USING (year)
ORDER BY h.year;
