# LVMH Financial Analytics: Interview Preparation Guide

This guide explains the workbook audit, financial formulas, Python implementation,
SQL examples, DCF, and limitations in beginner-friendly language. The project is a
local analytical case study. Forecasts and valuation assumptions are illustrative,
not LVMH guidance.

## 1. A concise project explanation

> “I built a local LVMH financial analytics project around a supplied Excel model. I
> audited all 17 worksheets and 817 formulas, extracted both formula text and cached
> Excel results without changing the source workbook, and independently checked the
> 2023-2025 reported figures against LVMH's official financial documents. I found that
> the apparent historical free-cash-flow gap is lease repayments: LVMH deducts those
> payments in its official operating FCF definition, while the workbook's simplified
> cash-flow bridge omitted that line. I rebuilt the workbook's WACC and DCF in Python,
> reconciled the output to Excel, stored the analysis in SQLite, and built an interactive
> Streamlit dashboard. I clearly separated reported actuals from illustrative
> forecasts and documented limitations around market inputs, net debt, leases, and
> share count.”

## 2. What the audit established

### Workbook integrity

- OpenPyXL opens the workbook in two modes: formula mode reads formula text; data-only
  mode reads saved Excel calculation results. OpenPyXL does not recalculate formulas.
- The pipeline inventories every populated cell and every formula, counts cached
  formula errors, checks for `#REF!`, and verifies that the workbook's SHA-256 hash is
  unchanged after the build.
- Python independently recalculates the WACC, base DCF, scenarios, and sensitivity
  table, then compares results to the workbook's stored values.

### Official-source verification

LVMH's official 2025 Financial Documents contain comparative 2023-2025 statements.
The project compares historical summary values and 2024-2025 business-group revenue
with that document. Its printed-page references are recorded in
`outputs/official_source_verification.csv`.

The official operating FCF bridge is:

| EUR millions | 2023 | 2024 | 2025 |
|---|---:|---:|---:|
| Net cash from operating activities | 18,400 | 18,924 | 18,874 |
| Operating investments | (7,478) | (5,531) | (4,567) |
| Repayment of lease liabilities | (2,818) | (2,915) | (2,974) |
| Operating free cash flow | 8,104 | 10,478 | 11,333 |

Use signed cash-flow lines and add them: `18,874 - 4,567 - 2,974 = 11,333` for 2025.
The workbook's historical FCF is already the reported value. Only its simplified
bridge lacks the separate lease-repayment line; the project does not rewrite reported
figures to force a reconciliation.

### D&A, lease, share, and debt interpretation

- The workbook's 2025 historical D&A/provisions proxy of EUR 8,001m equals the official
  EUR 4,858m net increase in depreciation, amortization and provisions plus
  EUR 3,143m depreciation of right-of-use assets. For 2024, EUR 4,568m + EUR 3,228m
  equals EUR 7,796m. Because provisions are in the first component, this is not pure
  depreciation and amortization.
- The 2025 lease liability of EUR 16,018m equals EUR 13,384m non-current plus
  EUR 2,634m current liabilities; 2024 totals EUR 17,832m.
- The 497.976118m denominator matches LVMH's 2025 diluted weighted-average shares.
  Weighted-average shares are an annual earnings-per-share denominator, not the
  exact diluted share count at 31 December 2025.
- Reported 2025 net financial debt is EUR 6,857m. LVMH's definition includes borrowings
  and derivative values, and nets cash plus specified financial assets. The workbook
  forecast simplifies net debt to gross debt less cash. Describe forecast debt as a
  proxy, not a fully reconciled company net-debt forecast.
- The DCF deducts net financial debt and lease liabilities separately. The WACC debt
  weighting uses gross financial debt but excludes lease liabilities; future lease
  additions and repayments are not separately forecast. The supplied model does not
  document a fully matched lease-adjusted FCFF/WACC convention.

## 3. Financial formulas

### Revenue and profitability

**Year-over-year revenue growth**

```text
Revenue growth = current-year revenue / prior-year revenue - 1
```

For 2025, use EUR 80,807m / EUR 84,683m - 1, or approximately -4.6%.

**Segment forecast**

```text
Forecast segment revenue = prior-year segment revenue * (1 + assumed growth rate)
```

The segment growth rates are workbook assumptions. They are not reported actuals or
management guidance.

**Gross profit**

```text
Gross profit = revenue - cost of sales
Gross margin = gross profit / revenue
```

**Recurring operating margin**

```text
Recurring operating margin = recurring operating profit / revenue
```

**Net margin**

```text
Net profit margin before non-controlling interests = net profit / revenue
Net profit attributable to the Group margin = Group-share net profit / revenue
```

The workbook distinguishes recurring operating profit from operating profit (EBIT);
other operating income and expenses can make them different.

**Debt and interest**

```text
Closing gross debt = long-term borrowings + short-term borrowings
Forecast net-debt proxy = closing gross debt - forecast cash
Implied financing rate = net financial expense / average opening and closing gross debt
```

The reported historical net-debt figures are taken from the workbook's historical
summary. The gross-debt-less-cash formula is used for forecast years only and is not
equivalent to LVMH's published net-debt definition, which also includes specified
financial assets and derivatives.

### Working capital

The workbook uses a 365-day convention:

```text
Inventory days = inventory / cost of sales * 365
Receivable days = trade receivables / revenue * 365
Payable days = trade payables / cost of sales * 365
Cash conversion cycle = inventory days + receivable days - payable days
Operating working capital = inventory + trade receivables - trade payables
Change in working capital = current-period working capital - prior-period working capital
```

A positive increase in operating working capital consumes cash and reduces FCFF. A
decrease releases cash; subtracting a negative change therefore increases FCFF.
Forecast inventory, receivables, and payables are calculated from the forecast cost,
revenue, and assumed days.

### Free cash flow and valuation

**Unlevered free cash flow (FCFF)**

```text
NOPAT = EBIT * (1 - tax rate)
FCFF = NOPAT + D&A - CapEx - change in operating working capital
```

NOPAT means net operating profit after tax. Add back depreciation because it reduced
accounting profit but did not use cash in that period. Subtract capital expenditure
because it is a cash investment. Subtract the increase in operating working capital
because it ties up cash.

**Cost of equity using CAPM**

```text
Cost of equity = risk-free rate + beta * equity risk premium
```

With the workbook's assumptions: `3.0% + 1.10 * 5.0% = 8.5%`.

**After-tax cost of debt**

```text
After-tax cost of debt = pre-tax cost of debt * (1 - tax rate)
```

At 3.5% pre-tax cost of debt and 28% tax: `3.5% * (1 - 28%) = 2.52%`.

**Weighted average cost of capital**

```text
Equity weight = market equity value / (market equity value + gross debt)
Debt weight = gross debt / (market equity value + gross debt)
WACC = equity weight * cost of equity + debt weight * after-tax cost of debt
```

The workbook uses illustrative equity value of EUR 250,000m and gross financial debt
of EUR 20,343m. These weights are approximately 92.5% equity and 7.5% debt, resulting
in a WACC of approximately 8.05%. The arithmetic is reproducible; the market-derived
inputs are not independently validated by the issuer's financial statements.

**Discounted cash flow**

```text
PV of year-t FCFF = FCFF_t / (1 + WACC)^t
Terminal value = final forecast FCFF * (1 + terminal growth) / (WACC - terminal growth)
Enterprise value = sum of forecast FCFF present values + terminal value present value
Equity value = enterprise value - net debt - other equity claims
Value per share = equity value / diluted weighted-average shares
```

The DCF uses a year-end convention. WACC must be greater than terminal growth; the
Python function raises a `ValueError` if that condition is violated. The workbook's
equity bridge subtracts net financial debt, minority interests, minority purchase
commitments, and lease liabilities. The 2025 combined claims are EUR 30,683m.

### Scenario and Monte Carlo analysis

- The bear, base, and bull cases use the workbook's scenario-specific FCFF, WACC, and
  terminal-growth assumptions.
- The Monte Carlo function samples annual revenue-growth adjustment, operating-margin
  adjustment, WACC, and terminal growth using triangular distributions bounded by
  workbook-based ranges.
- NumPy's random generator uses a fixed seed, so the same code produces the same
  10,000 draws.
- A simulated percentile is a percentile of the selected assumptions, not a real-world
  probability that the share price will reach that value.

## 4. Python functions

### `models/dcf.py`

| Function | Plain-language purpose |
|---|---|
| `calculate_wacc` | Calculates CAPM cost of equity, after-tax debt cost, capital weights, and WACC from explicit inputs. |
| `calculate_dcf` | Discounts forecast FCFF, calculates Gordon-growth terminal value, subtracts claims, and divides by shares. It validates finite cash flows and requires WACC above terminal growth. |
| `build_forecast_fcff` | Applies annual growth and margin adjustments, forecasts revenue and working capital, then calculates FCFF. |
| `run_monte_carlo` | Repeats the forecast and DCF calculation for seeded, bounded triangular draws; returns one record per trial. |

`Valuation` is an immutable data class that keeps the DCF outputs together:
present value of forecast FCFF, terminal value, present value of terminal value,
enterprise value, equity value, and value per share.

### `src/build_project.py`

| Function | Plain-language purpose |
|---|---|
| `_find_row` | Finds a worksheet row by its column-A label; raises a clear error if the label is absent. |
| `_value` | Reads one labeled cell, such as a WACC input or DCF assumption. |
| `_series` | Reads a labeled row into a year-to-value mapping using year headers. |
| `_scenario_section` | Reads a scenario table until the year rows end and returns it as a Pandas table. |
| `_formula_audit` | Counts formulas, records formula text and cached values, and finds missing caches, cached errors, and `#REF!`. |
| `_cell_inventory` | Records every populated workbook cell and its formula or saved value. |
| `_save_csv` | Writes a DataFrame to CSV with consistent numeric formatting. |
| `_make_database` | Replaces the SQLite analysis tables with the generated DataFrames and adds useful indexes. |
| `_build_charts` | Creates static Matplotlib charts and an interactive Plotly segment chart. |
| `_ratio_value` | Safely retrieves one year/ratio pair for the report. |
| `_write_report` | Generates the equity-research-style Markdown report from the current outputs and audit findings. |
| `build` | Orchestrates extraction, official comparisons, forecast/DCF calculations, validation, CSV/SQLite export, charts, and report creation. |

### `dashboard/app.py`

| Function | Plain-language purpose |
|---|---|
| `load_data` | Reads the needed SQLite tables once and caches them for the Streamlit session. |
| `assumption` | Retrieves a named valuation assumption from the assumptions table. |
| `format_eur_m` / `format_percent` | Formats values for readable KPI cards. |
| `download_frame` | Creates a CSV download button for a Pandas table. |
| `style_figure` | Applies the dashboard's white, navy, and champagne chart theme. |

## 5. SQL query walkthrough

All examples are in `sql/queries.sql`.

1. **Combine actual and forecast group revenue:** `UNION ALL` stacks the historical and
   forecast tables into one year-ordered result. It is not a relational join.
2. **CTE and aggregates:** a CTE first totals segment revenue and counts distinct
   segments for each year; the outer query displays the summary.
3. **Segment year-over-year growth:** `LAG` returns the previous revenue within each
   segment, so the query can calculate growth without a self-join.
4. **Group revenue year-over-year growth:** `LAG` compares a year with the prior
   historical year. `NULLIF` prevents division by zero.
5. **Ratios and revenue join:** a CTE combines actual and forecast revenue, then a
   join attaches revenue to each ratio for the same year. A `CASE` expression only
   multiplies margins by revenue; it leaves day-count and leverage ratios unconverted.
6. **Monte Carlo aggregation:** `COUNT`, `MIN`, `AVG`, and `MAX` summarize the simulated
   value-per-share distribution.
7. **Official FCF reconciliation:** joins the independently sourced lease-payment
   bridge to the workbook's reported historical FCF so a reviewer can see the exact
   components and difference.

## 6. Common interview questions

**Why include lease repayments in the historical FCF bridge?**  
LVMH explicitly includes lease repayments in its operating FCF definition. Under IFRS
16, lease cash payments include interest and principal components. The project uses
the issuer's reported table and does not invent an adjustment.

**Is EUR 490.90 an official target price?**  
No. It is a model output conditional on workbook WACC, terminal growth, forecast FCFF,
equity claims, and the annual weighted-average share denominator. No market price or
independently sourced valuation assumptions are provided.

**Why is the D&A figure called a proxy?**  
The historical add-back combines depreciation/amortization and provisions with
right-of-use depreciation. The provision amount is not disclosed separately in that
line, so it cannot be called pure D&A.

**What is the key net-debt limitation?**  
The reported actual is LVMH's net financial debt under its published definition. The
forecast schedule instead calculates gross debt less cash and does not forecast the
other financial assets and derivatives in the published definition.

**Why use SQLite?**  
SQLite makes the generated analysis portable and queryable without a separate database
server. It supports joins and window functions for repeatable analysis.

**What would you improve with more time or market data?**  
Source daily market prices, risk-free rates, beta methodology, equity-risk premium,
debt pricing, and a point-in-time diluted share count. Build a lease-adjusted FCFF and
WACC convention, improve the net-debt forecast, add a fully sourced three-statement
history, and recalibrate forecast ranges from documented evidence.
