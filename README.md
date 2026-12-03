# LVMH Financial Analytics

A company-level financial modelling case study that connects official LVMH reporting to an Excel three-statement forecast, Python valuation engine, SQLite analytics layer, and Streamlit dashboard.

This is an independent educational research project. It is not affiliated with, commissioned by, or endorsed by LVMH, and it is not investment advice.

**Live dashboard:** [lvmh-financial-analytics.streamlit.app](https://lvmh-financial-analytics.streamlit.app/)

All forward-looking outputs are illustrative case-study assumptions. They are not company guidance, investment advice, or a price target. The valuation is not calibrated to current market data.

## Project overview

- Audits a 17-sheet Excel model and reconciles selected historical values with LVMH’s FY2025 reporting.
- Builds reported 2023–2025 group history, reported 2024–2025 segment history, and illustrative 2026–2030 forecasts.
- Calculates FCFF, WACC, a Gordon growth DCF, scenario and sensitivity analyses, and 10,000-run Monte Carlo distributions under two shock structures.
- Publishes generated data to SQLite and serves it through a seven-tab Streamlit dashboard.
- Separates source verification, arithmetic reconciliation, and economic-model limitations in machine-readable outputs.

## Financial findings

### Reported history

LVMH reported FY2025 revenue of €80,807m, recurring operating profit of €17,755m, and net profit attributable to the Group of €10,878m. Revenue fell 1.7% in 2024 and 4.6% in 2025 based on reported revenue levels; recurring operating margin was 22.0% in 2025. Reported operating free cash flow rose from €8,104m in 2023 to €11,333m in 2025. Reported net financial debt was €6,857m at 31 December 2025.

The official operating free cash flow bridge includes lease-liability repayments:

```text
2025 operating FCF = €18,874m operating cash flow
                   - €4,567m operating investments
                   - €2,974m lease-liability repayments
                   = €11,333m
```

The full 2023–2025 reconciliation is in [`data/official_fcf_reconciliation.csv`](data/official_fcf_reconciliation.csv). Source-reported amounts are not changed to fit the model.

### Illustrative forecast and valuation

The five-year forecast uses workbook segment growth, operating-margin, tax, depreciation, CapEx, and working-capital assumptions. For 2030 it produces revenue of about €96,902m, EBIT of €23,741m, and FCFF of €17,171m.

At the 31 December 2025 valuation date, the base DCF uses a 7.74% illustrative WACC and 2.50% terminal growth. It produces enterprise value of €291,658m, equity value of €260,975m, and €524.07 per share. The share denominator is 497.976m FY2025 diluted weighted-average shares, used as a proxy because a point-in-time diluted share count was not established.

The previous workbook case was 8.05% WACC, €275,141m enterprise value, €244,458m equity value, and €490.90/share. The updated result is €524.07/share, up €33.17/share (6.8%). Forecast FCFF, the €30,683m enterprise-to-equity claims bridge, terminal growth, and share denominator were held constant for this comparison. The principal change was adding the €16,018m FY2025 lease liability to WACC debt weights at the same illustrative 3.5% pre-tax debt cost. That lowers WACC to 7.74%; the reduced discount rate increases present value. No dated market inputs were available to replace the illustrative risk-free rate, ERP, beta, debt cost, or €250bn equity-value input.

The €30,683m claims bridge comprises reported net financial debt (€6,857m), minority interests (€1,477m), minority purchase commitments (€6,331m), and lease liabilities (€16,018m). Lease liabilities are included in WACC debt weights and deducted once in the bridge. Forecast lease principal is treated as a financing cash outflow and excluded from FCFF.

Monte Carlo results are sensitivity distributions, not probability forecasts. With seed 42 and 10,000 runs per structure, the persistent-shock median was €501.55/share (5th–95th percentile: €416.62–€612.63); the annual-independent median was €501.16/share (€420.41–€606.22). These values describe the chosen simulated assumptions, not objective odds of fair value.

## Methodology

### Financial model

- Reported financial statements and illustrative forecast assumptions have distinct `data_status` fields in the generated datasets and dashboard.
- Historical revenue growth is calculated only when the preceding year exists and its revenue denominator is positive. SQL growth uses floating-point division; missing prior periods and invalid denominators return `NULL`.
- Net profit margin before non-controlling interests and net profit attributable to the Group margin are separately calculated to match LVMH's two reported profit lines.
- Forecast FCFF is `EBIT × (1 − tax rate) + D&A − CapEx − change in operating working capital`, discounted at year end. Terminal value uses the Gordon growth method.
- Forecast lease liabilities roll forward from opening liability, principal repayment, and additions/other movements. Forecast additions and remeasurements are set to zero because the workbook has no reliable input. Annual principal is held at the FY2025 reported €2,974m, capped at the opening liability. Cash flow and balance-sheet links are tested.
- WACC includes financial debt and IFRS 16 lease liabilities. Both receive the same 3.5% illustrative pre-tax debt cost. The 2025 lease liability is deducted once in the equity bridge. This is an explicit simplified convention; a lease-adjusted FCFF and debt-cost analysis using market-observed lease financing terms remains outside the available evidence.
- The forecast net-debt series is gross financial debt less forecast cash. It is a simplified proxy, not LVMH’s reported net financial debt definition, which also includes specified financial assets and derivatives.

### Monte Carlo and scenarios

The model retains 10,000 seeded runs per structure (20,000 combined). Inputs are sampled as independent triangular distributions: revenue-growth adjustment from −2% to +2% (mode 0%); recurring operating-margin adjustment from −3% to +2% (mode 0%); WACC from base ±1% (mode base); terminal growth from 1.5% to 3.0% (mode 2.5%). The four risk factors are independent of one another.

Under **persistent** shocks, each operating-factor draw is held across all five forecast years (within-factor year correlation = 1). Under **annual independent** shocks, operating draws are resampled each year (within-factor year correlation = 0). These are structural alternatives, not statistically fitted processes. The triangular bounds, modes, independence assumptions, and absence of observed forecast-error calibration limit interpretation. Sensitivity tables and bull/base/bear scenarios are mechanical outputs from the same forecast and claims methodology.

## Sources and dates

Historical values were checked against LVMH’s [FY2025 results](https://www.lvmh.com/en/publications/solid-performance-in-a-disrupted-global-economic-and-geopolitical-environment) and [2025 Financial Documents](https://lvmh-com.cdn.prismic.io/lvmh-com/aXjqHgIvOtkhB_8I_Financialdocuments-December31%2C2025.pdf). The financial documents provide comparative statements, segment results, weighted-average shares, lease balances, cash flow, and the net-debt definition. Source references are recorded alongside the comparisons in `outputs/official_source_verification.csv` (printed pages 2, 6–8, 18, 22, 24, 26, and 34). Financial statement and lease-balance observations are dated 31 December 2025. The workbook’s market-derived assumptions have no reliable source or observation date and remain explicitly illustrative.

The connected GitHub repository is **public** (verified 3 December 2026), and the workbook is intentionally included because it is required for a full rebuild. Its earlier `.gitignore` rule has been removed. The workbook contains publicly sourced historical results and illustrative assumptions; its updated copy has no external links, external formulas, hidden sheets, comments, hyperlinks, or personal author metadata. Automated text scanning returned only generic ignore-rule wording; manual review found no credentials in the project files or ZIP archive. The ZIP archive is ignored and is not part of the repository. The dashboard reads the included SQLite database and does not need Excel at runtime.

## Technical architecture

```text
dashboard/app.py                 Seven-tab Streamlit dashboard
models/dcf.py                    WACC, FCFF, DCF, sensitivity, and Monte Carlo functions
src/build_project.py             Workbook audit, source checks, dataset generation, report builder
LVMH_Reviewed_Financial_Model.xlsx Excel model and source assumptions
data/lvmh_financials.sqlite       Dashboard and SQL database
data/*.csv                       Historical, segment, forecast, valuation, and simulation datasets
sql/queries.sql                  Eight analytical SQLite queries
tests/                            DCF, SQL, database, pipeline, and dashboard tests
outputs/                          Formula audit, source checks, validations, and chart exports
reports/                          Equity research audit and interview preparation
```

## Install and run

Use Python 3.12 or newer. From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m src.build_project
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

The build audits the workbook and regenerates datasets, SQLite, charts, and the equity research report. It does not edit the workbook. The dashboard can run directly from the checked-in generated database. `requirements.txt` contains dashboard dependencies; `requirements-dev.txt` adds build and test dependencies.

## Validation

The full test suite exercises source reconciliation, SQL calculations and edge cases, DCF/WACC/lease logic, sensitivity direction, database consistency, and Streamlit startup.

**Verified snapshot (3 December 2026):** the isolated test run passed **24 tests**; the project pipeline passed **214/214 validations**, comprising **48 official-source comparisons** and 166 arithmetic reconciliations. Monte Carlo output contains **10,000 persistent-shock runs** and **10,000 annual-independent-shock runs** (20,000 total; seed 42). The two structures and their assumptions are described above. These counts describe that run and should be refreshed after future model changes. `outputs/model_validation.csv` separates source verification from arithmetic reconciliation; `outputs/economic_model_review.csv` records economic assumptions and limitations.

## Limitations

- 2023 is a historical summary year; segment history begins in 2024. A complete historical three-statement series is unavailable.
- Revenue growth is not adjusted for changes in scope or currency unless explicitly included in the cited official source; the project computes reported-revenue growth.
- Risk-free rate, equity-risk premium, beta, cost of debt, equity-value WACC weight, and terminal growth are illustrative assumptions without dated market evidence.
- D&A/provisions is a historical cash-flow add-back proxy, not standalone depreciation and amortization. Forecast D&A and fixed-asset movements use simplified workbook drivers.
- No reliable forecast lease additions, renewals, or remeasurement assumptions were supplied; zero forecast additions and fixed principal repayment are illustrative.
- IFRS 16 treatment follows one simplified enterprise-value convention: lease liabilities enter WACC weights and are deducted once from enterprise value, while lease principal is excluded from FCFF and shown as a financing cash flow. The workbook does not separately forecast right-of-use assets, lease additions, interest, or remeasurement; the D&A/provisions proxy is blended.
- Cash accumulation depends on the simplified dividend, debt, and balance-sheet assumptions. Forecast cash and net debt are not company guidance.
- FY2025 weighted-average diluted shares are not a point-in-time diluted share count.
- Simulation distributions are assumption-driven and not calibrated to historical forecast errors, implied volatility, or market-implied probabilities.
- The valuation is based on FY2025 information as of 31 December 2025; 2026 interim results are not incorporated.

## AI-assisted development disclosure

AI assistance was used to review code and financial formulas, develop tests, and improve documentation. Official historical inputs were cross-checked to cited LVMH disclosures; generated valuations remain illustrative model outputs that require analyst review. AI was not used as a source for market inputs or reported financial facts.
