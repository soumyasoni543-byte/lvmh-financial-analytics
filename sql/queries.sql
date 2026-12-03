-- 1) Combine reported and forecast group revenue by year.
SELECT h.year, h.data_status, h.revenue_eur_m AS revenue_eur_m
FROM historical_financials AS h
UNION ALL
SELECT f.year, f.data_status, f.revenue_eur_m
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
WITH segment_history AS (
    SELECT year, segment, revenue_eur_m,
           LAG(year) OVER (PARTITION BY segment ORDER BY year) AS prior_year,
           LAG(revenue_eur_m) OVER (PARTITION BY segment ORDER BY year) AS prior_revenue_eur_m
    FROM segment_revenue
)
SELECT year, segment, revenue_eur_m,
       CASE WHEN prior_year = year - 1 AND prior_revenue_eur_m > 0
            THEN 1.0 * revenue_eur_m / prior_revenue_eur_m - 1 END AS yoy_growth
FROM segment_history
ORDER BY segment, year;

-- 4) Window function: historical revenue growth.
WITH revenue_history AS (
    SELECT year, revenue_eur_m,
           LAG(year) OVER (ORDER BY year) AS prior_year,
           LAG(revenue_eur_m) OVER (ORDER BY year) AS prior_revenue_eur_m
    FROM historical_financials
)
SELECT year, revenue_eur_m,
       CASE WHEN prior_year = year - 1 AND prior_revenue_eur_m > 0
            THEN 1.0 * revenue_eur_m / prior_revenue_eur_m - 1 END AS yoy_growth
FROM revenue_history
ORDER BY year;

-- 5) Financial ratios joined to reported and forecast revenue.
WITH group_revenue AS (
    SELECT year, revenue_eur_m FROM historical_financials
    UNION ALL
    SELECT year, revenue_eur_m FROM financial_forecasts
)
SELECT r.year, r.ratio, r.value, g.revenue_eur_m,
       CASE
           WHEN r.value IS NOT NULL AND g.revenue_eur_m IS NOT NULL AND r.ratio IN (
               'gross_profit_margin',
               'recurring_operating_margin',
               'net_profit_margin',
               'net_profit_group_share_margin',
               'operating_fcf_margin'
           )
           THEN r.value * g.revenue_eur_m
       END AS implied_margin_metric_eur_m
FROM financial_ratios AS r
LEFT JOIN group_revenue AS g USING (year)
ORDER BY r.year, r.ratio;

-- 6) Aggregate simulation valuation distribution.
SELECT shock_structure,
       COUNT(*) AS iterations,
       MIN(value_per_share_eur) AS min_value_eur,
       AVG(value_per_share_eur) AS mean_value_eur,
       MAX(value_per_share_eur) AS max_value_eur
FROM monte_carlo_results
GROUP BY shock_structure
ORDER BY shock_structure;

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

-- 8) Forecast cash, net debt and IFRS 16 lease-liability roll-forward.
SELECT year, cash_eur_m, gross_financial_debt_eur_m,
       net_financial_debt_eur_m, lease_liability_repayments_eur_m,
       lease_liabilities_eur_m
FROM financial_forecasts
ORDER BY year;
