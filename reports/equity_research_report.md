# LVMH Equity Research and Financial Model Review

**Valuation basis:** 31 December 2025; illustrative 2026–2030 forecasts.  
**Currency:** EUR; financial statement and valuation amounts are in EUR million unless noted.  
**Status:** Analytical case study, not investment advice or company guidance.

## Company overview

LVMH is a diversified luxury goods group. The source workbook divides revenue among
Wines & Spirits, Fashion & Leather Goods, Perfumes & Cosmetics, Watches & Jewelry,
Selective Retailing, and Other Activities. This analysis uses only workbook values
and independently compares the reported periods and segment actuals with LVMH's official
2025 financial documents.

## Official-source verification

The workbook's historical summary figures were compared with LVMH's official 2025
Financial Documents, which provide comparative statements for 2023–2025. Revenue by
business group was checked for 2024–2025. The source-check CSV records the official
reference, workbook value, difference, and status for each comparison; **48**
numeric comparisons match.

Official summary values (EUR millions):

|   year |   revenue_eur_m |   recurring_operating_profit_eur_m |   operating_free_cash_flow_eur_m |   net_financial_debt_eur_m |
|-------:|----------------:|-----------------------------------:|---------------------------------:|---------------------------:|
|   2023 |          86,153 |                             22,802 |                            8,104 |                     10,746 |
|   2024 |          84,683 |                             19,571 |                           10,478 |                      9,228 |
|   2025 |          80,807 |                             17,755 |                           11,333 |                      6,857 |

### Operating free cash flow bridge

LVMH defines operating free cash flow as net cash from operating activities plus the
negative operating-investment and lease-liability-repayment cash flows. The source
workbook contains the reported operating free cash flow, but its simplified cash flow
bridge omits the lease-repayment line. Adding the official lease repayments reconciles
the reported figures exactly; no financial data has been changed or artificially
adjusted.

|   year |   net_cash_from_operating_activities_eur_m |   operating_investments_eur_m |   lease_liability_repayments_eur_m |   calculated_operating_fcf_eur_m |   reported_operating_fcf_eur_m |   difference_eur_m |
|-------:|-------------------------------------------:|------------------------------:|-----------------------------------:|---------------------------------:|-------------------------------:|-------------------:|
|   2023 |                                      18400 |                         -7478 |                              -2818 |                             8104 |                           8104 |                  0 |
|   2024 |                                      18924 |                         -5531 |                              -2915 |                            10478 |                          10478 |                  0 |
|   2025 |                                      18874 |                         -4567 |                              -2974 |                            11333 |                          11333 |                  0 |

LVMH explains that under IFRS 16 fixed lease payments are divided between interest and
principal, while its operating-free-cash-flow measure treats lease payments as operating
components. The full official reconciliation is on printed page 26 of the
[2025 Financial Documents](https://lvmh-com.cdn.prismic.io/lvmh-com/aXjqHgIvOtkhB_8I_Financialdocuments-December31%2C2025.pdf); the
[2025 results release](https://www.lvmh.com/en/publications/solid-performance-in-a-disrupted-global-economic-and-geopolitical-environment) provides the reported headline figures.

### Depreciation, leases, shares, and net debt

- The workbook's historical D&A/provisions proxy is not pure D&A. For 2025, its
  EUR 8,001m equals the official EUR 4,858m “net increase in depreciation,
  amortization and provisions” plus EUR 3,143m depreciation of right-of-use assets.
  The 2024 bridge is EUR 4,568m + EUR 3,228m = EUR 7,796m. Provisions remain embedded
  in the first component, so the proxy should not be described as standalone D&A.
- The source workbook's 2025 lease liability of EUR 16,018m matches LVMH's
  EUR 13,384m non-current plus EUR 2,634m current lease liabilities. The 2024 total
  also matches at EUR 17,832m.
- The workbook's 497.976118m share denominator matches the official 2025 diluted
  weighted-average share count. It is an annual weighted average, not a verified
  point-in-time diluted share count on the valuation date; per-share value is therefore
  an illustrative proxy.
- LVMH's reported 2025 net financial debt is EUR 6,857m and excludes lease liabilities.
  Its published definition also nets current financial assets and derivative values.
  The forecast debt schedule simplifies this to gross financial debt less cash. This
  forecast proxy is not fully comparable to LVMH's reported measure and is not presented
  as a verified net-debt forecast.
- The DCF includes financial debt and lease liabilities in WACC debt weights, excludes
  lease principal from FCFF, and deducts the 2025 lease claim once in the equity bridge.
  The same illustrative debt cost is applied to lease and financial debt. Lease additions
  and remeasurements are not forecast; annual principal repayments are held at the 2025
  reported amount, so the forecast lease schedule remains a simplifying assumption.

Source references: LVMH [2025 full-year results page](https://www.lvmh.com/en/financial-calendar/2025-full-year-results) and
[2025 Financial Documents](https://lvmh-com.cdn.prismic.io/lvmh-com/aXjqHgIvOtkhB_8I_Financialdocuments-December31%2C2025.pdf); printed pages 2, 6–8,
18, 22, 24, 26, and 34. These documents report the consolidated and segment history,
weighted-average shares, lease balances, cash-flow bridge, and net-debt definition.
They do not substantiate the workbook's market-derived WACC inputs.

## Historical performance

Reported revenue was EUR 86,153m in 2023 and EUR 80,807m
in 2025 (-3.2% two-year CAGR).
From 2023 to 2025, recurring operating margin moved from
26.5% to
22.0%, while operating free
cash flow increased from EUR 8,104m to
EUR 11,333m. Net financial debt declined from
EUR 10,746m to EUR 6,857m.
The history is limited to the three annual summary periods supplied.

## Segment analysis

The workbook reports segment revenue for 2024–2025 and supplies annual segment growth
assumptions for 2026–2030. Forecast segment revenue is derived from these stated growth
rates; it is not reported actual data or company guidance. See
`data/segment_revenue.csv` for each segment and year.

| segment                 |   2024 revenue (EUR m) |   2025 revenue (EUR m) | 2025 YoY growth   |   2030 forecast revenue (EUR m) | 2025–2030 forecast CAGR   |
|:------------------------|-----------------------:|-----------------------:|:------------------|--------------------------------:|:--------------------------|
| Fashion & Leather Goods |                  41060 |                  37770 | -8.0%             |                       43268.1   | 2.8%                      |
| Other Activities        |                    504 |                    671 | 33.1%             |                         792.977 | 3.4%                      |
| Perfumes & Cosmetics    |                   8418 |                   8174 | -2.9%             |                        9747.2   | 3.6%                      |
| Selective Retailing     |                  18262 |                  18348 | 0.5%              |                       23183.5   | 4.8%                      |
| Watches & Jewelry       |                  10577 |                  10486 | -0.9%             |                       13639.2   | 5.4%                      |
| Wines & Spirits         |                   5862 |                   5358 | -8.6%             |                        6271.1   | 3.2%                      |

## Financial forecasts

The 2030 illustrative forecast has revenue of EUR 96,902m,
EBIT of EUR 23,741m, and FCFF of
EUR 17,171m. Revenue is built from segment growth assumptions.
The income statement and cash flow assumptions are those stated in the workbook:
margin targets, 28% tax, D&A/revenue, CapEx/revenue, working-capital ratios, and a
simplified balance sheet/cash flow.

## Valuation methodology and result

Valuation date: 31 December 2025. Market-derived assumptions remain illustrative
because no reliable dated market inputs were available.

The DCF discounts 2026–2030 unlevered free cash flow at the workbook-derived WACC and
uses the Gordon growth method for terminal value. FCFF follows
`EBIT × (1 − tax) + D&A − CapEx − change in operating working capital`.
The resulting illustrative WACC is 7.74%; terminal growth is
2.50%. Enterprise value is
EUR 291,658m, illustrative equity value is
EUR 260,975m, and implied value is
EUR 524.07 per share.

The equity bridge deducts net financial debt, minority interests, minority purchase
commitments, and lease liabilities as shown in the source workbook. The share count is
the supplied 2025 diluted weighted-average share count used as an outstanding-share
proxy. No current market price is supplied, so no market-price upside/downside or
recommendation is presented.

### Change from the previous workbook valuation

The previous base case was 8.05% WACC, EUR 275,141m enterprise value, EUR 244,458m
equity value, and EUR 490.90 per share. The revised base case is 7.74%, EUR 291,658m,
EUR 260,975m, and EUR 524.07 per share, respectively (+EUR 33.17/share, or 6.8%).
Forecast FCFF, terminal growth, the EUR 30,683m claims bridge, and diluted weighted-
average share proxy are unchanged. The WACC change reflects adding EUR 16,018m of
FY2025 lease liabilities to debt weights at the same illustrative 3.5% pre-tax debt cost.
All market-derived inputs remain illustrative and have no reliable dated source.

## Working capital and liquidity

The workbook's 2025 operating working capital was
23.2% of revenue, with a cash
conversion cycle of 212.7 days.
The 2030 working-capital-to-revenue ratio is forecast at
22.3%. The workbook does not
provide a complete historical current-asset/current-liability breakdown for a current
ratio analysis.

### Workbook scenario analysis (illustrative)

| scenario   | wacc   | terminal_growth   |   pv_forecast_fcff_eur_m |   terminal_value_eur_m |   pv_terminal_value_eur_m |   enterprise_value_eur_m |   equity_value_eur_m |   value_per_share_eur | data_status           |
|:-----------|:-------|:------------------|-------------------------:|-----------------------:|--------------------------:|-------------------------:|---------------------:|----------------------:|:----------------------|
| Bear       | 8.74%  | 1.50%             |                 49770.71 |              196899.13 |                 129504.10 |                179274.81 |            148591.81 |                298.39 | illustrative_scenario |
| Base       | 7.74%  | 2.50%             |                 60325.75 |              335841.91 |                 231332.29 |                291658.05 |            260975.05 |                524.07 | illustrative_scenario |
| Bull       | 6.74%  | 3.00%             |                 69699.38 |              550672.16 |                 397414.07 |                467113.45 |            436430.45 |                876.41 | illustrative_scenario |

### Monte Carlo analysis (illustrative, not a probability forecast)

The analysis runs 10,000 draws per structure with seed 42. Revenue-growth shocks use a
triangular distribution from -2% to +2%, with a 0% mode. Recurring operating-margin
shocks range from -3% to +2%, also with a 0% mode. WACC ranges from base WACC -1% to
+1%, with its mode at base. Terminal growth ranges from 1.5% to 3.0%, with a 2.5% mode.
The four risk factors are sampled independently. Persistent operating shocks are held
constant across all five forecast years, so each factor has 1.0 within-factor year
correlation. Annual independent shocks are redrawn each year, so that correlation is
0.0. Both outputs are sensitivity distributions, not empirical probabilities.

| shock_structure    |   iterations |   median |    p05 |    p95 |
|:-------------------|-------------:|---------:|-------:|-------:|
| annual_independent |    10,000.00 |   501.16 | 420.41 | 606.22 |
| persistent         |    10,000.00 |   501.55 | 416.62 | 612.63 |

Persistent shocks represent a multi-year operating deviation. Annual independent shocks
allow operating assumptions to reverse from year to year. Neither structure is
calibrated to observed forecast errors or market-implied probabilities.

## Investment thesis and key risks

**Evidence-based positives:** historical net financial debt declined over 2023–2025;
reported operating free cash flow rose; and the workbook forecasts a recovery in revenue
and operating margins after 2026. **Counterpoints:** 2023–2025 revenue and recurring
operating profit declined, and the valuation is highly dependent on long-run margin,
WACC, and terminal-growth assumptions.

Key risks include weaker-than-assumed demand or segment growth; failure to restore
operating margins; working-capital requirements; execution and capital-allocation
outcomes; interest-rate and discount-rate changes; and the model's simplified treatment
of leases, debt, and cash flows. These are analytical risks, not predictions.

## Model audit, assumptions, and limitations

- Workbook inspection found 17 worksheets and
  862 formulas. Cached formula errors:
  0; formulas lacking cached results:
  0.
- Python recalculates the valuation from the stored workbook inputs and checks it
  against the workbook's cached outputs; OpenPyXL itself does not calculate Excel formulas.
- Historical detail is incomplete: only summary financials are supplied for 2023;
  the workbook has no 2023 segment detail or full three-statement history.
- Historical operating free cash flow reconciles to LVMH's published bridge. Forecast
  lease principal is treated as financing cash flow, lease liabilities are included in
  WACC capital weights, and the lease claim is deducted once in the equity bridge.
- D&A/provisions is a verified cash-flow add-back proxy, not pure D&A. Historical
  fixed-asset movements are residuals.
- Forecast cash and financing assume constant gross financial debt, 50% dividend payout,
  fixed annual lease principal equal to the 2025 reported amount, and no forecast lease
  originations or other lease remeasurements. Cash remains sensitive to these assumptions.
- Risk-free rate, equity-risk premium, beta, cost of debt, illustrative equity value,
  and terminal growth remain illustrative because reliable market sources and observation
  dates are unavailable. Lease debt uses the same illustrative cost as financial debt.
  The 28% forecast tax rate is an assumption, not the 2025 effective tax rate.
- The forecast net-debt proxy omits financial assets and derivatives included in
  LVMH's reported net-debt definition. Future lease originations are not forecast because
  the workbook has no reliable lease-addition assumption.
- The verified diluted weighted-average share count is not a point-in-time count.
- Forecasts, scenario adjustments, and simulation ranges are illustrative assumptions,
  not reported data or issuer guidance. 2026 interim results are not incorporated.

## Quality assurance

Executed validation checks: **214/214 passed**.

| category                  |   checks |   passed |   failed |
|:--------------------------|---------:|---------:|---------:|
| arithmetic_reconciliation |      166 |      166 |        0 |
| source_verification       |       48 |       48 |        0 |

Source comparisons and arithmetic reconciliations are tracked separately. Economic
assumptions and model limitations are listed in `outputs/economic_model_review.csv`.
Workbook formulas, source checks, and cash/lease roll-forwards are recorded in `outputs/`.
