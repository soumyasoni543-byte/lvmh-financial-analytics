# LVMH Financial Analytics

An independent financial-analysis case study featuring reported historical results,
segment analysis, a five-year illustrative forecast, DCF valuation, scenario analysis,
and a Streamlit dashboard.

> **Important:** Forecasts, WACC inputs, scenarios, and valuation outputs are
> illustrative model results, not LVMH guidance, an investment recommendation, or
> a price target. Historical company data is distinguished from model assumptions.

## Dashboard visual previews

These are reproducible financial visualizations included in the dashboard and project
outputs. The live dashboard adds interactive tabs, filters, and DCF controls.

![Reported historical LVMH financial performance](outputs/historical_performance.png)

![Illustrative DCF value-per-share sensitivity](outputs/sensitivity_heatmap.png)

![Illustrative Monte Carlo value-per-share distribution](outputs/valuation_distribution.png)

## Executive readout

- 2025 reported revenue was EUR 80,807m, recurring operating profit was EUR 17,755m,
  and net profit attributable to the Group was EUR 10,878m. Revenue declined 4.6%
  year over year and recurring operating margin was 22.0%.
- Fashion & Leather Goods revenue decreased 8.0% and Wines & Spirits decreased 8.6%
  in 2025; Selective Retailing increased 0.5%.
- Reported operating free cash flow increased from EUR 8,104m in 2023 to
  EUR 11,333m in 2025, while reported net financial debt declined from EUR 10,746m
  to EUR 6,857m.
- LVMH's reported operating free cash flow deducts both operating investments and
  lease-liability repayments from operating cash flow. Those lease repayments
  reconcile the apparent gap in the workbook's simplified historical bridge; no
  reported figures were changed.
- The reproducible base-case DCF uses an illustrative 8.05% WACC and 2.50% terminal
  growth, producing EUR 275.1bn enterprise value, EUR 244.5bn illustrative equity
  value, and EUR 490.90 per share. These are assumption-sensitive model outputs,
  not a market-price target.

## Data, sources, and cloud operation

The dashboard loads the pre-generated [`data/lvmh_financials.sqlite`](data/lvmh_financials.sqlite)
database. It does **not** open or require the original Excel workbook. The database
contains the generated historical, segment, forecast, ratio, valuation-assumption,
scenario, Monte Carlo, and official FCF-reconciliation tables. Related CSV datasets
are also included in [`data/`](data/).

Historical figures were checked against LVMH's [2025 full-year results](https://www.lvmh.com/en/financial-calendar/2025-full-year-results)
and [2025 Financial Documents](https://lvmh-com.cdn.prismic.io/lvmh-com/aXjqHgIvOtkhB_8I_Financialdocuments-December31%2C2025.pdf).
The official document includes comparative 2023-2025 consolidated statements.

Printed-page references: pp. 2 and 6-8 (group and business-group revenue and recurring
operating profit); p. 18 (net financial debt); p. 22 (income statement and weighted-
average shares); p. 24 (lease liabilities); p. 26 (cash flow and operating FCF bridge);
and p. 34 (net financial debt definition).

The source workbook and private project ZIP are intentionally excluded from the
repository by [`.gitignore`](.gitignore). They are not needed to run the deployed
dashboard. The detailed workbook cell and formula inventories are also excluded
because they reproduce workbook contents; the aggregate audit summary remains included.
Rebuilding the workbook audit and regenerating all datasets requires the private
source workbook; that source file is not part of this public-facing project.

## Methodology and limitations

### Historical analysis

Revenue growth is current-year revenue divided by prior-year revenue, less one.
Gross, recurring operating, and net margins are their respective profit measures
divided by revenue. Net-debt-to-equity uses reported net financial debt and total
equity. Working-capital measures follow the supplied model's operating schedule and
day-count conventions.

The official historical operating FCF bridge is:

```text
Operating free cash flow
  = net cash from operating activities
  + operating investments (negative cash-flow line)
  + repayment of lease liabilities (negative cash-flow line)
```

For 2025: EUR 18,874m - EUR 4,567m - EUR 2,974m = EUR 11,333m. The full 2023-2025
reconciliation is available in [`data/official_fcf_reconciliation.csv`](data/official_fcf_reconciliation.csv).
Do not deduct historical lease payments a second time when using reported operating
FCF.

### Forecast and valuation

The five-year forecast applies model growth, margin, tax, D&A, capital-expenditure,
and working-capital assumptions. FCFF is calculated as:

```text
FCFF = EBIT * (1 - tax rate) + D&A - CapEx - change in operating working capital
Cost of equity = risk-free rate + beta * equity risk premium
After-tax cost of debt = pre-tax cost of debt * (1 - tax rate)
WACC = equity weight * cost of equity + debt weight * after-tax cost of debt
Terminal value = final forecast FCFF * (1 + terminal growth) / (WACC - terminal growth)
Enterprise value = PV of forecast FCFF + PV of terminal value
Equity value = enterprise value - net debt and other claims
Value per share = equity value / diluted weighted-average shares
```

The DCF uses year-end discounting and a Gordon Growth terminal value. The dashboard
lets users change WACC and terminal growth and displays a sensitivity grid.
Bear/base/bull cases follow the model scenario inputs. The 10,000 seeded Monte Carlo
iterations use bounded triangular distributions; the resulting distribution is a
sensitivity exercise, **not** an empirically calibrated probability forecast.

### What is not independently verified

- Risk-free rate, equity risk premium, beta, cost of debt, illustrative equity value,
  and terminal growth are market-derived model assumptions without a cited market-data
  source or observation date.
- Forecast tax rate, margins, segment growth, D&A/revenue, CapEx/revenue,
  working-capital ratios, scenario adjustments, and future outcomes are assumptions,
  not LVMH guidance.
- 497.976118m is the official 2025 diluted weighted-average share count, not a
  verified point-in-time diluted count on 31 December 2025.
- The 2024-2025 D&A/provisions comparison is a combined proxy, not pure depreciation
  and amortization.
- Forecast net debt is a simplified gross-debt-less-cash proxy. LVMH's definition
  also includes specified current financial assets and derivative values.
- Lease liabilities are deducted in the equity bridge but are not included in the
  WACC debt weighting; future lease additions and payments are not separately
  forecast. The FCFF/WACC lease treatment is therefore not fully matched.
- The simplified forecast holds gross debt and other liabilities constant and assumes
  a 50% dividend payout with no other asset movements, mechanically producing cash
  accumulation.
- Detailed historical statements and segment coverage are limited by the source
  model: segment data begins in 2024, and 2023 is a historical summary year.

## Architecture

```text
dashboard/app.py                 Streamlit dashboard; reads generated SQLite data
data/lvmh_financials.sqlite      Prebuilt dashboard database (no workbook needed)
data/*.csv                       Generated financial and valuation datasets
models/dcf.py                    WACC, FCFF forecast, DCF, and Monte Carlo logic
outputs/                          Audit results, validations, and chart exports
reports/                          Equity research and interview-preparation documents
sql/queries.sql                  Seven example queries using joins, CTEs, windows, and aggregates
src/build_project.py             Private-workbook audit and dataset-generation pipeline
tests/                            Dashboard, DCF, pipeline, and cloud-data checks
requirements.txt                 Streamlit Cloud runtime dependencies
requirements-dev.txt             Local model-build and test dependencies
```

## Run locally

Use Python 3.12. From the project directory:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

The dashboard reads only the included SQLite database. To run tests:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

The workbook-dependent pipeline test is skipped when the private workbook is absent.
If you have the original workbook locally, the full audit and dataset-generation
pipeline is:

```powershell
.\.venv\Scripts\python.exe -m src.build_project
```

That command requires `LVMH_Reviewed_Financial_Model.xlsx` in the project root and
will not modify it.

## GitHub and free Streamlit Community Cloud deployment

Streamlit Community Cloud currently offers free app hosting. A deployment from a
public repository is publicly viewable by default; a private repository can deploy
privately after granting Community Cloud private-repository access. Private apps have
their own usage and sharing limits. Review the current [Community Cloud documentation](https://docs.streamlit.io/deploy/streamlit-community-cloud)
before deployment.

**Publication approval gate:** No account has been connected, repository created,
code uploaded, or app deployed as part of this preparation. Keep the repository
private during setup. Do not change it to public, make the app public, or share its
URL until you have explicitly approved public release. The generated financial
datasets and valuation assumptions will be visible to anyone if committed to a
public repository.

1. **Sign in to GitHub.** Create a GitHub account if needed, then sign in. Confirm
   that the local private workbook and ZIP are ignored:

   ```powershell
   git check-ignore -v LVMH_Reviewed_Financial_Model.xlsx LVMH_Financial_Analytics_Project.zip
   git status --short --ignored
   ```

   Do not add credentials, `.env` files, or Streamlit secrets. This project needs no
   API keys.

2. **Connect Streamlit Community Cloud.** Visit
   [share.streamlit.io](https://share.streamlit.io/), sign in, and choose
   **Connect GitHub account**. Authorize Streamlit for the repositories you intend
   to use. Public-repository access is the basic connection; private-repository
   access is an additional permission. You need repository admin access to deploy.

3. **Create a private GitHub repository for staging.** In GitHub Desktop, sign in
   to your GitHub account, choose **File → Add local repository**, and select this
   project folder. Review the file list and commit the project files. Choose
   **Publish repository**, use a clear name such as `lvmh-financial-analytics`, and
   keep **Private** selected. Confirm that neither the Excel workbook nor the ZIP
   appears in the files to publish. Do not make the repository public yet.

4. **Deploy a private preview.** In Community Cloud, choose **Create app** and
   select the private repository, `main` branch, and entrypoint
   `dashboard/app.py`. Select Python 3.12 in advanced settings. The root
   `requirements.txt` lists the app dependencies; no secrets or external system
   packages are required. Deploying from a private repository keeps the app private
   by default, subject to Community Cloud's current limits and access controls.

5. **Verify the preview.** Wait for the app to finish building. Confirm the
   executive overview, historical and segment tabs, DCF sliders, sensitivity chart,
   scenarios, downloads, and generated-data tables load. If it fails, inspect the
   Community Cloud build and app logs. The database must remain at
   `data/lvmh_financials.sqlite` in the repository.

6. **Only after explicit approval, publish publicly.** Change repository visibility
   to **Public** in GitHub settings and confirm the app's sharing setting is public.
   Community Cloud apps inherit repository permissions by default, but verify the
   app setting before sharing the URL. Stop before this step unless public release
   has been approved.

Official setup references:
[Connect GitHub](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/connect-your-github-account) ·
[App dependencies](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies) ·
[Deploy an app](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) ·
[App visibility](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)

## Quality assurance snapshot

The generated project snapshot records 169/169 financial validations, 45 official
source comparisons with zero mismatches, and exact 2023-2025 operating FCF
reconciliation. The test suite also checks the generated database independently of
the private workbook. Refer to the current validation files under `outputs/`; rerun
tests before describing later changes as validated.
