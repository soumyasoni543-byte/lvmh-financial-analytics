"""Extract, audit, value, and publish local LVMH analytics outputs."""

from __future__ import annotations

import json
import math
import sqlite3
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import plotly.express as px
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = ROOT / "LVMH_Reviewed_Financial_Model.xlsx"
OFFICIAL_RESULTS_URL = "https://www.lvmh.com/en/financial-calendar/2025-full-year-results"
OFFICIAL_RELEASE_URL = "https://www.lvmh.com/en/publications/solid-performance-in-a-disrupted-global-economic-and-geopolitical-environment"
OFFICIAL_FINANCIAL_DOCUMENTS_URL = (
    "https://lvmh-com.cdn.prismic.io/lvmh-com/"
    "aXjqHgIvOtkhB_8I_Financialdocuments-December31%2C2025.pdf"
)
sys.path.insert(0, str(ROOT))
from models.dcf import calculate_dcf, calculate_wacc, run_monte_carlo  # noqa: E402


def _find_row(ws: Any, label: str) -> int:
    target = label.strip().casefold()
    for row in range(1, ws.max_row + 1):
        value = ws.cell(row, 1).value
        if isinstance(value, str) and value.strip().casefold() == target:
            return row
    raise KeyError(f"{label!r} was not found in worksheet {ws.title!r}, column A.")


def _value(ws: Any, label: str, column: int = 2) -> Any:
    return ws.cell(_find_row(ws, label), column).value


def _series(ws: Any, label: str, header_row: int = 1) -> dict[int, float]:
    row = _find_row(ws, label)
    values: dict[int, float] = {}
    for column in range(2, ws.max_column + 1):
        header = ws.cell(header_row, column).value
        if isinstance(header, str):
            year_text = header.strip()[:4]
            if year_text.isdigit():
                value = ws.cell(row, column).value
                if isinstance(value, (int, float)):
                    values[int(year_text)] = float(value)
    return values


def _scenario_section(ws: Any, title: str) -> pd.DataFrame:
    title_row = _find_row(ws, title)
    header_row = title_row
    headers = {
        str(ws.cell(header_row, col).value).strip(): col
        for col in range(2, ws.max_column + 1)
        if ws.cell(header_row, col).value is not None
    }
    records: list[dict[str, float | int]] = []
    for row in range(header_row + 1, ws.max_row + 1):
        year_value = ws.cell(row, 1).value
        if not isinstance(year_value, (int, float)) or not 1900 <= year_value <= 2200:
            break
        record: dict[str, float | int] = {"year": int(year_value)}
        for scenario, col in headers.items():
            value = ws.cell(row, col).value
            if isinstance(value, (int, float)):
                record[scenario] = float(value)
        records.append(record)
    return pd.DataFrame(records)


def _formula_audit(formula_book: Any, value_book: Any) -> tuple[pd.DataFrame, dict[str, Any]]:
    entries = []
    sheet_summary = []
    total_formulas = 0
    missing_cached_values = 0
    cached_errors = 0
    formula_reference_errors = 0
    for sheet_name in formula_book.sheetnames:
        formula_ws = formula_book[sheet_name]
        value_ws = value_book[sheet_name]
        sheet_formula_count = 0
        for row in formula_ws.iter_rows():
            for cell in row:
                cached = value_ws[cell.coordinate].value
                if cell.data_type == "f":
                    sheet_formula_count += 1
                    total_formulas += 1
                    missing_cache = cached is None
                    missing_cached_values += int(missing_cache)
                    entries.append(
                        {
                            "sheet": sheet_name,
                            "cell": cell.coordinate,
                            "formula": cell.value,
                            "cached_value": cached,
                            "cached_value_missing": missing_cache,
                        }
                    )
                    formula_reference_errors += int("#REF!" in str(cell.value).upper())
                if value_ws[cell.coordinate].data_type == "e":
                    cached_errors += 1
        sheet_summary.append({"sheet": sheet_name, "formula_count": sheet_formula_count})
    return pd.DataFrame(entries), {
        "worksheet_count": len(formula_book.sheetnames),
        "formula_count": total_formulas,
        "formulas_missing_cached_value": missing_cached_values,
        "cached_formula_errors": cached_errors,
        "formula_reference_errors": formula_reference_errors,
        "per_sheet_formula_counts": sheet_summary,
    }


def _cell_inventory(formula_book: Any, value_book: Any) -> pd.DataFrame:
    records = []
    for sheet_name in formula_book.sheetnames:
        formula_ws = formula_book[sheet_name]
        value_ws = value_book[sheet_name]
        for row in formula_ws.iter_rows():
            for cell in row:
                cached_value = value_ws[cell.coordinate].value
                if cell.value is None and cached_value is None:
                    continue
                records.append(
                    {
                        "sheet": sheet_name,
                        "cell": cell.coordinate,
                        "cell_type": "formula" if cell.data_type == "f" else "value",
                        "formula": cell.value if cell.data_type == "f" else "",
                        "calculated_or_stored_value": cached_value,
                    }
                )
    return pd.DataFrame(records)


def _save_csv(frame: pd.DataFrame, path: Path) -> None:
    frame.to_csv(path, index=False, float_format="%.12g")


def _make_database(
    db_path: Path,
    historical: pd.DataFrame,
    segments: pd.DataFrame,
    forecast: pd.DataFrame,
    ratios: pd.DataFrame,
    assumptions: pd.DataFrame,
    scenarios: pd.DataFrame,
    simulations: pd.DataFrame,
    fcf_reconciliation: pd.DataFrame,
) -> None:
    with sqlite3.connect(db_path) as connection:
        for table_name, frame in (
            ("historical_financials", historical),
            ("segment_revenue", segments),
            ("financial_forecasts", forecast),
            ("financial_ratios", ratios),
            ("valuation_assumptions", assumptions),
            ("scenario_results", scenarios),
            ("monte_carlo_results", simulations),
            ("official_fcf_reconciliation", fcf_reconciliation),
        ):
            frame.to_sql(table_name, connection, if_exists="replace", index=False)
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_segment_year ON segment_revenue(year)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_forecast_year ON financial_forecasts(year)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_simulation_id ON monte_carlo_results(simulation_id)"
        )


def _build_charts(
    historical: pd.DataFrame,
    segments: pd.DataFrame,
    sensitivity: pd.DataFrame,
    simulations: pd.DataFrame,
) -> None:
    palette = {"navy": "#17283F", "champagne": "#C7AA79", "blue": "#49647F"}
    hist = historical.set_index("year")
    fig, axes = plt.subplots(2, 1, figsize=(10, 8), constrained_layout=True)
    hist[["revenue_eur_m", "recurring_operating_profit_eur_m", "net_profit_eur_m"]].plot(
        ax=axes[0], marker="o", color=[palette["navy"], palette["blue"], palette["champagne"]]
    )
    axes[0].set_title("LVMH reported historical performance")
    axes[0].set_ylabel("EUR million")
    axes[0].grid(alpha=0.25)
    margin_frame = pd.DataFrame(
        {
            "Gross margin": hist["gross_profit_eur_m"] / hist["revenue_eur_m"],
            "Recurring operating margin": hist["recurring_operating_profit_eur_m"]
            / hist["revenue_eur_m"],
            "Net margin": hist["net_profit_eur_m"] / hist["revenue_eur_m"],
        }
    )
    margin_frame.plot(ax=axes[1], marker="o", color=[palette["navy"], palette["blue"], palette["champagne"]])
    axes[1].set_title("Historical margins")
    axes[1].set_ylabel("Margin")
    axes[1].yaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:.0%}"))
    axes[1].grid(alpha=0.25)
    fig.savefig(ROOT / "outputs" / "historical_performance.png", dpi=160)
    plt.close(fig)

    pivot = sensitivity.pivot(index="wacc", columns="terminal_growth", values="value_per_share_eur")
    fig, ax = plt.subplots(figsize=(9, 6), constrained_layout=True)
    image = ax.imshow(pivot.values, cmap="YlOrBr", aspect="auto")
    ax.set_xticks(range(len(pivot.columns)), [f"{value:.1%}" for value in pivot.columns])
    ax.set_yticks(range(len(pivot.index)), [f"{value:.1%}" for value in pivot.index])
    ax.set_xlabel("Terminal growth")
    ax.set_ylabel("WACC")
    ax.set_title("Illustrative DCF value per share sensitivity (EUR)")
    for row in range(pivot.shape[0]):
        for col in range(pivot.shape[1]):
            ax.text(col, row, f"{pivot.iloc[row, col]:.0f}", ha="center", va="center", fontsize=8)
    fig.colorbar(image, ax=ax, label="EUR per share")
    fig.savefig(ROOT / "outputs" / "sensitivity_heatmap.png", dpi=160)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 6), constrained_layout=True)
    for structure, color, label in (
        ("persistent", palette["navy"], "Persistent operating shocks"),
        ("annual_independent", palette["champagne"], "Independent annual shocks"),
    ):
        values = simulations.loc[
            simulations["shock_structure"] == structure, "value_per_share_eur"
        ]
        ax.hist(values, bins=50, color=color, alpha=0.48, label=label)
        ax.axvline(values.median(), color=color, linewidth=2)
    ax.legend(frameon=False)
    ax.set_title("DCF value per share under two shock structures")
    ax.set_xlabel("EUR per share")
    ax.set_ylabel("Simulation count")
    ax.grid(axis="y", alpha=0.25)
    fig.savefig(ROOT / "outputs" / "valuation_distribution.png", dpi=160)
    plt.close(fig)

    chart = px.bar(
        segments[segments["year"].isin([2024, 2025, 2026, 2030])],
        x="year",
        y="revenue_eur_m",
        color="segment",
        title="Segment revenue: reported actuals and illustrative forecasts",
        color_discrete_sequence=[palette["navy"], palette["blue"], palette["champagne"]],
    )
    chart.write_html(ROOT / "outputs" / "segment_revenue.html", include_plotlyjs="cdn")


def _ratio_value(ratios: pd.DataFrame, year: int, name: str) -> float:
    value = ratios.loc[(ratios["year"] == year) & (ratios["ratio"] == name), "value"]
    if value.empty:
        raise KeyError(f"Ratio {name!r} for {year} was not generated.")
    return float(value.iloc[0])


def _write_report(
    historical: pd.DataFrame,
    segments: pd.DataFrame,
    forecast: pd.DataFrame,
    ratios: pd.DataFrame,
    dcf_values: dict[str, float],
    scenarios: pd.DataFrame,
    simulations: pd.DataFrame,
    validation: pd.DataFrame,
    audit_summary: dict[str, Any],
    fcf_reconciliation: pd.DataFrame,
    official_source_verification: pd.DataFrame,
) -> None:
    first = historical.iloc[0]
    last = historical.iloc[-1]
    final_forecast = forecast.iloc[-1]
    segment_summary = segments.pivot(index="segment", columns="year", values="revenue_eur_m")
    segment_summary["2025 YoY growth"] = segment_summary[2025] / segment_summary[2024] - 1
    segment_summary["2025–2030 forecast CAGR"] = (
        segment_summary[2030] / segment_summary[2025]
    ) ** (1 / 5) - 1
    segment_summary = segment_summary[
        [2024, 2025, "2025 YoY growth", 2030, "2025–2030 forecast CAGR"]
    ].rename(
        columns={
            2024: "2024 revenue (EUR m)",
            2025: "2025 revenue (EUR m)",
            2030: "2030 forecast revenue (EUR m)",
        }
    )
    segment_summary["2025 YoY growth"] = segment_summary["2025 YoY growth"].map(
        lambda value: f"{value:.1%}"
    )
    segment_summary["2025–2030 forecast CAGR"] = segment_summary[
        "2025–2030 forecast CAGR"
    ].map(lambda value: f"{value:.1%}")
    segment_markdown = segment_summary.to_markdown()
    scenario_display = scenarios.copy()
    for percentage_column in ("wacc", "terminal_growth"):
        scenario_display[percentage_column] = scenario_display[percentage_column].map(
            lambda value: f"{value:.2%}"
        )
    scenario_markdown = scenario_display.to_markdown(index=False, floatfmt=".2f")
    verified_source_checks = int(
        (official_source_verification["status"] == "verified").sum()
    )
    official_summary_frame = historical[
        [
            "year",
            "revenue_eur_m",
            "recurring_operating_profit_eur_m",
            "operating_free_cash_flow_eur_m",
            "net_financial_debt_eur_m",
        ]
    ].copy()
    official_summary_frame["year"] = official_summary_frame["year"].astype(str)
    official_summary = official_summary_frame.to_markdown(index=False, floatfmt=",.0f")
    fcf_reconciliation_frame = fcf_reconciliation[
        [
            "year",
            "net_cash_from_operating_activities_eur_m",
            "operating_investments_eur_m",
            "lease_liability_repayments_eur_m",
            "calculated_operating_fcf_eur_m",
            "reported_operating_fcf_eur_m",
            "difference_eur_m",
        ]
    ].copy()
    fcf_reconciliation_frame["year"] = fcf_reconciliation_frame["year"].astype(str)
    fcf_reconciliation_markdown = fcf_reconciliation_frame.to_markdown(
        index=False, floatfmt=",.0f"
    )
    checks_passed = int(validation["passed"].sum())
    validation_category_table = (
        validation.groupby("category")["passed"]
        .agg(checks="size", passed="sum")
    )
    validation_category_table["failed"] = (
        validation_category_table["checks"] - validation_category_table["passed"]
    )
    validation_category_markdown = validation_category_table.to_markdown()
    report = f"""# LVMH Equity Research and Financial Model Review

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
reference, workbook value, difference, and status for each comparison; **{verified_source_checks}**
numeric comparisons match.

Official summary values (EUR millions):

{official_summary}

### Operating free cash flow bridge

LVMH defines operating free cash flow as net cash from operating activities plus the
negative operating-investment and lease-liability-repayment cash flows. The source
workbook contains the reported operating free cash flow, but its simplified cash flow
bridge omits the lease-repayment line. Adding the official lease repayments reconciles
the reported figures exactly; no financial data has been changed or artificially
adjusted.

{fcf_reconciliation_markdown}

LVMH explains that under IFRS 16 fixed lease payments are divided between interest and
principal, while its operating-free-cash-flow measure treats lease payments as operating
components. The full official reconciliation is on printed page 26 of the
[2025 Financial Documents]({OFFICIAL_FINANCIAL_DOCUMENTS_URL}); the
[2025 results release]({OFFICIAL_RELEASE_URL}) provides the reported headline figures.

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

Source references: LVMH [2025 full-year results page]({OFFICIAL_RESULTS_URL}) and
[2025 Financial Documents]({OFFICIAL_FINANCIAL_DOCUMENTS_URL}); printed pages 2, 6–8,
18, 22, 24, 26, and 34. These documents report the consolidated and segment history,
weighted-average shares, lease balances, cash-flow bridge, and net-debt definition.
They do not substantiate the workbook's market-derived WACC inputs.

## Historical performance

Reported revenue was EUR {first.revenue_eur_m:,.0f}m in 2023 and EUR {last.revenue_eur_m:,.0f}m
in 2025 ({(last.revenue_eur_m / first.revenue_eur_m) ** 0.5 - 1:.1%} two-year CAGR).
From 2023 to 2025, recurring operating margin moved from
{first.recurring_operating_profit_eur_m / first.revenue_eur_m:.1%} to
{last.recurring_operating_profit_eur_m / last.revenue_eur_m:.1%}, while operating free
cash flow increased from EUR {first.operating_free_cash_flow_eur_m:,.0f}m to
EUR {last.operating_free_cash_flow_eur_m:,.0f}m. Net financial debt declined from
EUR {first.net_financial_debt_eur_m:,.0f}m to EUR {last.net_financial_debt_eur_m:,.0f}m.
The history is limited to the three annual summary periods supplied.

## Segment analysis

The workbook reports segment revenue for 2024–2025 and supplies annual segment growth
assumptions for 2026–2030. Forecast segment revenue is derived from these stated growth
rates; it is not reported actual data or company guidance. See
`data/segment_revenue.csv` for each segment and year.

{segment_markdown}

## Financial forecasts

The 2030 illustrative forecast has revenue of EUR {final_forecast.revenue_eur_m:,.0f}m,
EBIT of EUR {final_forecast.ebit_eur_m:,.0f}m, and FCFF of
EUR {final_forecast.fcff_eur_m:,.0f}m. Revenue is built from segment growth assumptions.
The income statement and cash flow assumptions are those stated in the workbook:
margin targets, 28% tax, D&A/revenue, CapEx/revenue, working-capital ratios, and a
simplified balance sheet/cash flow.

## Valuation methodology and result

Valuation date: 31 December 2025. Market-derived assumptions remain illustrative
because no reliable dated market inputs were available.

The DCF discounts 2026–2030 unlevered free cash flow at the workbook-derived WACC and
uses the Gordon growth method for terminal value. FCFF follows
`EBIT × (1 − tax) + D&A − CapEx − change in operating working capital`.
The resulting illustrative WACC is {dcf_values["wacc"]:.2%}; terminal growth is
{dcf_values["terminal_growth"]:.2%}. Enterprise value is
EUR {dcf_values["enterprise_value"]:,.0f}m, illustrative equity value is
EUR {dcf_values["equity_value"]:,.0f}m, and implied value is
EUR {dcf_values["value_per_share"]:,.2f} per share.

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
{_ratio_value(ratios, 2025, "working_capital_to_revenue"):.1%} of revenue, with a cash
conversion cycle of {_ratio_value(ratios, 2025, "cash_conversion_cycle_days"):.1f} days.
The 2030 working-capital-to-revenue ratio is forecast at
{_ratio_value(ratios, 2030, "working_capital_to_revenue"):.1%}. The workbook does not
provide a complete historical current-asset/current-liability breakdown for a current
ratio analysis.

### Workbook scenario analysis (illustrative)

{scenario_markdown}

### Monte Carlo analysis (illustrative, not a probability forecast)

The analysis runs 10,000 draws per structure with seed 42. Revenue-growth shocks use a
triangular distribution from -2% to +2%, with a 0% mode. Recurring operating-margin
shocks range from -3% to +2%, also with a 0% mode. WACC ranges from base WACC -1% to
+1%, with its mode at base. Terminal growth ranges from 1.5% to 3.0%, with a 2.5% mode.
The four risk factors are sampled independently. Persistent operating shocks are held
constant across all five forecast years, so each factor has 1.0 within-factor year
correlation. Annual independent shocks are redrawn each year, so that correlation is
0.0. Both outputs are sensitivity distributions, not empirical probabilities.

{simulations.groupby("shock_structure")["value_per_share_eur"].agg(
    iterations="count", median="median", p05=lambda x: x.quantile(.05),
    p95=lambda x: x.quantile(.95)
).to_markdown(floatfmt=",.2f")}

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

- Workbook inspection found {audit_summary["worksheet_count"]} worksheets and
  {audit_summary["formula_count"]} formulas. Cached formula errors:
  {audit_summary["cached_formula_errors"]}; formulas lacking cached results:
  {audit_summary["formulas_missing_cached_value"]}.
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

Executed validation checks: **{checks_passed}/{len(validation)} passed**.

{validation_category_markdown}

Source comparisons and arithmetic reconciliations are tracked separately. Economic
assumptions and model limitations are listed in `outputs/economic_model_review.csv`.
Workbook formulas, source checks, and cash/lease roll-forwards are recorded in `outputs/`.
"""
    (ROOT / "reports" / "equity_research_report.md").write_text(report, encoding="utf-8")


def build() -> dict[str, Any]:
    if not WORKBOOK.exists():
        raise FileNotFoundError(f"Original workbook not found: {WORKBOOK}")
    for folder in ("data", "outputs", "reports"):
        (ROOT / folder).mkdir(exist_ok=True)

    formula_book = load_workbook(WORKBOOK, data_only=False, read_only=False)
    value_book = load_workbook(WORKBOOK, data_only=True, read_only=False)
    formula_audit, audit_summary = _formula_audit(formula_book, value_book)
    _save_csv(formula_audit, ROOT / "outputs" / "formula_audit.csv")
    _save_csv(
        _cell_inventory(formula_book, value_book),
        ROOT / "outputs" / "workbook_cell_inventory.csv",
    )
    hist_ws = value_book["Historical Financials"]
    historical = pd.DataFrame(
        [
            {
                "year": year,
                "data_status": "reported",
                "revenue_eur_m": _series(hist_ws, "Revenue")[year],
                "cost_of_goods_sold_eur_m": _series(hist_ws, "Cost of Goods Sold")[year],
                "gross_profit_eur_m": _series(hist_ws, "Gross Profit")[year],
                "recurring_operating_profit_eur_m": _series(
                    hist_ws, "Recurring Operating Profit"
                )[year],
                "net_profit_eur_m": _series(hist_ws, "Net Profit")[year],
                "net_profit_group_share_eur_m": _series(
                    hist_ws, "Net Profit - Group Share"
                )[year],
                "operating_free_cash_flow_eur_m": _series(
                    hist_ws, "Operating Free Cash Flow"
                )[year],
                "net_financial_debt_eur_m": _series(hist_ws, "Net Financial Debt")[year],
                "total_equity_eur_m": _series(hist_ws, "Total Equity")[year],
            }
            for year in (2023, 2024, 2025)
        ]
    )
    official_annual_values = {
        2023: {
            "revenue_eur_m": 86153,
            "cost_of_goods_sold_eur_m": 26876,
            "gross_profit_eur_m": 59277,
            "recurring_operating_profit_eur_m": 22802,
            "net_profit_eur_m": 15952,
            "net_profit_group_share_eur_m": 15174,
            "operating_free_cash_flow_eur_m": 8104,
            "net_financial_debt_eur_m": 10746,
            "total_equity_eur_m": 62701,
        },
        2024: {
            "revenue_eur_m": 84683,
            "cost_of_goods_sold_eur_m": 27918,
            "gross_profit_eur_m": 56765,
            "recurring_operating_profit_eur_m": 19571,
            "net_profit_eur_m": 12958,
            "net_profit_group_share_eur_m": 12550,
            "operating_free_cash_flow_eur_m": 10478,
            "net_financial_debt_eur_m": 9228,
            "total_equity_eur_m": 69287,
        },
        2025: {
            "revenue_eur_m": 80807,
            "cost_of_goods_sold_eur_m": 27279,
            "gross_profit_eur_m": 53528,
            "recurring_operating_profit_eur_m": 17755,
            "net_profit_eur_m": 11222,
            "net_profit_group_share_eur_m": 10878,
            "operating_free_cash_flow_eur_m": 11333,
            "net_financial_debt_eur_m": 6857,
            "total_equity_eur_m": 68949,
        },
    }
    official_fcf_inputs = {
        2023: (18400, -7478, -2818),
        2024: (18924, -5531, -2915),
        2025: (18874, -4567, -2974),
    }
    fcf_reconciliation = pd.DataFrame(
        [
            {
                "year": year,
                "net_cash_from_operating_activities_eur_m": operating_cash_flow,
                "operating_investments_eur_m": operating_investments,
                "lease_liability_repayments_eur_m": lease_repayments,
                "calculated_operating_fcf_eur_m": (
                    operating_cash_flow + operating_investments + lease_repayments
                ),
                "reported_operating_fcf_eur_m": official_annual_values[year][
                    "operating_free_cash_flow_eur_m"
                ],
                "difference_eur_m": (
                    operating_cash_flow
                    + operating_investments
                    + lease_repayments
                    - official_annual_values[year]["operating_free_cash_flow_eur_m"]
                ),
                "source_url": OFFICIAL_FINANCIAL_DOCUMENTS_URL,
                "source_reference": "2025 Financial Documents, printed p. 26",
            }
            for year, (
                operating_cash_flow,
                operating_investments,
                lease_repayments,
            ) in official_fcf_inputs.items()
        ]
    )
    segment_ws = value_book["Revenue Forecast"]
    segment_names = [
        "Wines & Spirits",
        "Fashion & Leather Goods",
        "Perfumes & Cosmetics",
        "Watches & Jewelry",
        "Selective Retailing",
        "Other Activities",
    ]
    segment_records = []
    for segment in segment_names:
        for year, amount in _series(segment_ws, segment).items():
            segment_records.append(
                {
                    "year": year,
                    "segment": segment,
                    "revenue_eur_m": amount,
                    "data_status": "reported" if year <= 2025 else "illustrative_forecast",
                }
            )
    segments = pd.DataFrame(segment_records).sort_values(["year", "segment"])
    segment_groups = segments.groupby("segment", sort=False)
    prior_segment_year = segment_groups["year"].shift(1)
    prior_segment_revenue = segment_groups["revenue_eur_m"].shift(1)
    valid_segment_comparisons = (
        (segments["year"] - prior_segment_year == 1) & (prior_segment_revenue > 0)
    )
    segments["yoy_growth"] = np.where(
        valid_segment_comparisons,
        segments["revenue_eur_m"] / prior_segment_revenue - 1,
        np.nan,
    )
    source_verification_records: list[dict[str, Any]] = []
    historical_source_labels = {
        "revenue_eur_m": ("Revenue", "printed pp. 6–7", ""),
        "cost_of_goods_sold_eur_m": (
            "Cost of sales (reported as a positive cost here)",
            "printed p. 7",
            "Official statement presents cost of sales as a negative expense.",
        ),
        "gross_profit_eur_m": (
            "Gross profit (official label: gross margin)",
            "printed p. 7",
            "",
        ),
        "recurring_operating_profit_eur_m": (
            "Profit from recurring operations",
            "printed pp. 2, 7",
            "",
        ),
        "net_profit_eur_m": (
            "Net profit before minority interests",
            "printed p. 22",
            "",
        ),
        "net_profit_group_share_eur_m": (
            "Net profit, Group share",
            "printed p. 22",
            "",
        ),
        "operating_free_cash_flow_eur_m": (
            "Operating free cash flow",
            "printed pp. 2, 26",
            "",
        ),
        "net_financial_debt_eur_m": (
            "Net financial debt",
            "printed pp. 2, 18",
            "The published measure excludes lease liabilities and minority purchase commitments.",
        ),
        "total_equity_eur_m": ("Equity", "printed p. 24", ""),
    }

    def add_source_verification(
        *,
        year: int | str,
        metric: str,
        workbook_value: float | None,
        official_value: float | None,
        reference: str,
        notes: str = "",
        status_override: str | None = None,
        source_url: str = OFFICIAL_FINANCIAL_DOCUMENTS_URL,
    ) -> None:
        difference = (
            None
            if workbook_value is None or official_value is None
            else float(workbook_value) - float(official_value)
        )
        status = status_override or (
            "not available in supplied workbook"
            if workbook_value is None
            else "verified"
            if abs(float(difference)) <= 0.01
            else "mismatch"
        )
        source_verification_records.append(
            {
                "year": year,
                "metric": metric,
                "workbook_value": workbook_value,
                "official_value": official_value,
                "difference": difference,
                "status": status,
                "official_reference": reference,
                "source_url": source_url,
                "notes": notes,
            }
        )

    for row in historical.to_dict("records"):
        year = int(row["year"])
        for field, (label, reference, notes) in historical_source_labels.items():
            add_source_verification(
                year=year,
                metric=label,
                workbook_value=float(row[field]),
                official_value=float(official_annual_values[year][field]),
                reference=reference,
                notes=notes,
            )

    for year in (2024, 2025):
        prior_year = year - 1
        actual_growth = (
            historical.loc[historical.year == year, "revenue_eur_m"].iloc[0]
            / historical.loc[historical.year == prior_year, "revenue_eur_m"].iloc[0]
            - 1
        )
        official_growth = (
            official_annual_values[year]["revenue_eur_m"]
            / official_annual_values[prior_year]["revenue_eur_m"]
            - 1
        )
        add_source_verification(
            year=year,
            metric="Reported revenue growth calculated from official revenue",
            workbook_value=float(actual_growth),
            official_value=float(official_growth),
            reference="printed pp. 6–7; 2025 results release",
            notes="Calculated from official reported revenues; the results release rounds reported growth to whole percentages.",
        )

    official_segment_values = {
        2024: {
            "Wines & Spirits": 5862,
            "Fashion & Leather Goods": 41060,
            "Perfumes & Cosmetics": 8418,
            "Watches & Jewelry": 10577,
            "Selective Retailing": 18262,
            "Other Activities": 504,
        },
        2025: {
            "Wines & Spirits": 5358,
            "Fashion & Leather Goods": 37770,
            "Perfumes & Cosmetics": 8174,
            "Watches & Jewelry": 10486,
            "Selective Retailing": 18348,
            "Other Activities": 671,
        },
    }
    for year, segment_values in official_segment_values.items():
        for segment, official_value in segment_values.items():
            workbook_value = float(
                segments.loc[
                    (segments["year"] == year) & (segments["segment"] == segment),
                    "revenue_eur_m",
                ].iloc[0]
            )
            add_source_verification(
                year=year,
                metric=f"Segment revenue: {segment}",
                workbook_value=workbook_value,
                official_value=float(official_value),
                reference="printed pp. 6–7",
                notes=(
                    "The official line is “Other activities and eliminations.”"
                    if segment == "Other Activities"
                    else ""
                ),
            )

    official_da_components = {
        2023: (4146, 3031),
        2024: (4568, 3228),
        2025: (4858, 3143),
    }
    historical_da_proxy = _series(
        value_book["CapEx and Depreciation"],
        "D&A and provisions proxy (historical)",
    )
    for year, (depreciation_and_provisions, rou_depreciation) in (
        official_da_components.items()
    ):
        add_source_verification(
            year=year,
            metric="Combined depreciation/provisions and ROU depreciation add-back",
            workbook_value=historical_da_proxy.get(year),
            official_value=float(depreciation_and_provisions + rou_depreciation),
            reference="printed p. 26",
            notes=(
                f"Official components: {depreciation_and_provisions:,} net increase "
                f"in depreciation, amortization and provisions + {rou_depreciation:,} "
                "right-of-use depreciation; not pure D&A."
            ),
        )

    official_lease_liabilities = {2023: 16538, 2024: 17832, 2025: 16018}
    lease_liabilities = _series(value_book["Balance Sheet"], "Lease Liabilities")
    for year, official_value in official_lease_liabilities.items():
        add_source_verification(
            year=year,
            metric="Lease liabilities",
            workbook_value=lease_liabilities.get(year),
            official_value=float(official_value),
            reference="printed p. 24",
            notes="2025 consists of EUR 13,384m non-current and EUR 2,634m current.",
        )

    diluted_shares = float(
        _value(
            value_book["DCF Valuation"],
            "Diluted Weighted Average Shares (Millions)",
        )
    )
    add_source_verification(
        year=2025,
        metric="Diluted weighted-average shares (millions)",
        workbook_value=diluted_shares,
        official_value=497.976118,
        reference="printed p. 22",
        notes="Annual weighted-average count, not point-in-time diluted shares.",
    )

    forecast_ws = value_book["Income Statement"]
    wc_ws = value_book["Working Capital"]
    dcf_ws = value_book["DCF Valuation"]
    balance_sheet_ws = value_book["Balance Sheet"]
    cash_flow_ws = value_book["Cash Flow Statement"]
    forecast_records = []
    for year in range(2026, 2031):
        forecast_records.append(
            {
                "year": year,
                "data_status": "illustrative_forecast",
                "revenue_eur_m": _series(forecast_ws, "Revenue")[year],
                "gross_profit_eur_m": _series(forecast_ws, "Gross Profit")[year],
                "recurring_operating_profit_eur_m": _series(
                    forecast_ws, "Recurring Operating Profit"
                )[year],
                "ebit_eur_m": _series(forecast_ws, "Operating Profit (EBIT)")[year],
                "net_profit_eur_m": _series(forecast_ws, "Net Profit")[year],
                "net_profit_group_share_eur_m": _series(
                    forecast_ws, "Net Profit - Group Share"
                )[year],
                "fcff_eur_m": _series(dcf_ws, "Unlevered Free Cash Flow")[year],
                "operating_working_capital_eur_m": _series(
                    wc_ws, "Operating Working Capital"
                )[year],
                "net_financial_debt_eur_m": _series(
                    value_book["Debt Schedule"],
                    "net financial debt (reported / forecast proxy)",
                )[year],
                "cash_eur_m": _series(balance_sheet_ws, "Cash and Cash Equivalents")[year],
                "gross_financial_debt_eur_m": _series(balance_sheet_ws, "Gross Financial Debt")[year],
                "lease_liabilities_eur_m": _series(balance_sheet_ws, "Lease Liabilities")[year],
                "lease_liability_repayments_eur_m": _series(
                    cash_flow_ws, "Lease Liability Repayments (financing cash flow)"
                )[year],
            }
        )
    forecast = pd.DataFrame(forecast_records)
    ratios_records = []
    historical_revenue = historical.set_index("year")["revenue_eur_m"].to_dict()
    for row in historical.to_dict("records"):
        year = row["year"]
        ratios_records.extend(
            [
                *(
                    [
                        {
                            "year": year,
                            "ratio": "revenue_yoy_growth",
                            "value": row["revenue_eur_m"] / historical_revenue[year - 1] - 1,
                        }
                    ]
                    if year > 2023
                    else []
                ),
                {"year": year, "ratio": "gross_profit_margin", "value": row["gross_profit_eur_m"] / row["revenue_eur_m"]},
                {"year": year, "ratio": "recurring_operating_margin", "value": row["recurring_operating_profit_eur_m"] / row["revenue_eur_m"]},
                {"year": year, "ratio": "net_profit_margin", "value": row["net_profit_eur_m"] / row["revenue_eur_m"]},
                {"year": year, "ratio": "net_profit_group_share_margin", "value": row["net_profit_group_share_eur_m"] / row["revenue_eur_m"]},
                {"year": year, "ratio": "operating_fcf_margin", "value": row["operating_free_cash_flow_eur_m"] / row["revenue_eur_m"]},
                {"year": year, "ratio": "net_debt_to_equity", "value": row["net_financial_debt_eur_m"] / row["total_equity_eur_m"]},
            ]
        )
    for row in forecast.to_dict("records"):
        previous_revenue = (
            float(historical_revenue[2025])
            if row["year"] == 2026
            else float(forecast.loc[forecast.year == row["year"] - 1, "revenue_eur_m"].iloc[0])
        )
        ratios_records.extend(
            [
                {"year": row["year"], "ratio": "revenue_yoy_growth", "value": row["revenue_eur_m"] / previous_revenue - 1},
                {"year": row["year"], "ratio": "gross_profit_margin", "value": row["gross_profit_eur_m"] / row["revenue_eur_m"]},
                {"year": row["year"], "ratio": "recurring_operating_margin", "value": row["recurring_operating_profit_eur_m"] / row["revenue_eur_m"]},
                {"year": row["year"], "ratio": "net_profit_margin", "value": row["net_profit_eur_m"] / row["revenue_eur_m"]},
                {"year": row["year"], "ratio": "net_profit_group_share_margin", "value": row["net_profit_group_share_eur_m"] / row["revenue_eur_m"]},
            ]
        )
    wc_metric_labels = {
        "working_capital_to_revenue": "Working Capital / Revenue",
        "inventory_days": "Inventory Days",
        "receivable_days": "Receivable Days",
        "payable_days": "Payable Days",
        "cash_conversion_cycle_days": "Cash Conversion Cycle",
    }
    for label, series_name in wc_metric_labels.items():
        for year, value in _series(wc_ws, series_name).items():
            ratios_records.append({"year": year, "ratio": label, "value": value})
    balance_sheet_ws = value_book["Balance Sheet"]
    debt_ws = value_book["Debt Schedule"]
    equity_series = _series(balance_sheet_ws, "Equity")
    cash_series = _series(balance_sheet_ws, "Cash and Cash Equivalents")
    gross_debt_series = _series(balance_sheet_ws, "Gross Financial Debt")
    net_debt_series = _series(debt_ws, "net financial debt (reported / forecast proxy)")
    for year in range(2024, 2031):
        ratios_records.append(
            {"year": year, "ratio": "cash_to_gross_debt", "value": cash_series[year] / gross_debt_series[year]}
        )
        if year >= 2026:
            ratios_records.append(
                {"year": year, "ratio": "net_debt_to_equity", "value": net_debt_series[year] / equity_series[year]}
            )
    ratios = pd.DataFrame(ratios_records)
    ratios["data_status"] = np.where(
        ratios["year"] <= 2025, "reported_or_historical_ratio", "illustrative_forecast"
    )

    wacc_ws = value_book["WACC"]
    wacc_inputs = {
        "risk_free_rate": _value(wacc_ws, "Risk-Free Rate"),
        "equity_risk_premium": _value(wacc_ws, "Equity Risk Premium"),
        "beta": _value(wacc_ws, "Levered Beta"),
        "pre_tax_cost_of_debt": _value(wacc_ws, "Pre-Tax Cost of Debt"),
        "tax_rate": _value(wacc_ws, "Tax Rate"),
        "equity_value_eur_m": _value(wacc_ws, "Illustrative Market Equity Value (EUR M)"),
        "gross_debt_eur_m": _value(wacc_ws, "Gross Financial Debt (EUR M)"),
        "lease_debt_eur_m": _value(wacc_ws, "Lease Liabilities included in WACC (EUR M)"),
        "terminal_growth": _value(wacc_ws, "Terminal Growth Rate"),
        "cost_of_equity": _value(wacc_ws, "Cost of Equity"),
        "after_tax_cost_of_debt": _value(wacc_ws, "After-Tax Cost of Debt"),
    }
    add_source_verification(
        year=2025,
        metric="Gross financial debt used in WACC",
        workbook_value=float(wacc_inputs["gross_debt_eur_m"]),
        official_value=20343.0,
        reference="printed p. 24",
        notes="EUR 12,418m long-term plus EUR 7,925m short-term borrowings.",
    )
    add_source_verification(
        year=2025,
        metric="Lease liabilities included in WACC",
        workbook_value=float(wacc_inputs["lease_debt_eur_m"]),
        official_value=float(official_lease_liabilities[2025]),
        reference="printed p. 24",
        notes="Non-current and current IFRS 16 lease liabilities; same illustrative debt cost is applied in WACC.",
    )
    for key, label in (
        ("risk_free_rate", "Risk-free rate"),
        ("equity_risk_premium", "Equity risk premium"),
        ("beta", "Levered beta"),
        ("pre_tax_cost_of_debt", "Pre-tax cost of debt"),
        ("equity_value_eur_m", "Illustrative market equity value"),
        ("terminal_growth", "Terminal growth rate"),
    ):
        add_source_verification(
            year="Valuation",
            metric=label,
            workbook_value=float(wacc_inputs[key]),
            official_value=None,
            reference="Workbook WACC assumption; no external market source provided",
            notes="Workbook assumption; market-source, observation date, or issuer guidance is not provided.",
            status_override="illustrative; not independently verifiable",
            source_url="",
        )
    add_source_verification(
        year="Forecast",
        metric="Forecast tax rate",
        workbook_value=float(wacc_inputs["tax_rate"]),
        official_value=None,
        reference="Workbook forecast assumption; not issuer guidance",
        notes="The workbook applies a 28% forecast tax assumption.",
        status_override="illustrative; not independently verifiable",
        source_url="",
    )
    add_source_verification(
        year=2025,
        metric="Tax assumption versus reported effective tax rate",
        workbook_value=float(wacc_inputs["tax_rate"]),
        official_value=5476 / 16698,
        reference="printed p. 22",
        notes="The reported ratio is tax expense EUR 5,476m / pre-tax profit EUR 16,698m; this is historical actual versus forecast assumption, not a like-for-like test.",
        status_override="reference only; not directly comparable",
    )
    official_source_verification = pd.DataFrame(source_verification_records)
    wacc = calculate_wacc(
        wacc_inputs["risk_free_rate"],
        wacc_inputs["equity_risk_premium"],
        wacc_inputs["beta"],
        wacc_inputs["pre_tax_cost_of_debt"],
        wacc_inputs["tax_rate"],
        wacc_inputs["equity_value_eur_m"],
        wacc_inputs["gross_debt_eur_m"],
        wacc_inputs["lease_debt_eur_m"],
        wacc_inputs["pre_tax_cost_of_debt"],
    )
    claims_labels = (
        "Net Financial Debt",
        "Minority Interests",
        "Minority Purchase Commitments",
        "Lease Liabilities",
    )
    claims = sum(float(_value(dcf_ws, label)) for label in claims_labels)
    diluted_shares = float(_value(dcf_ws, "Diluted Weighted Average Shares (Millions)"))
    fcff = np.array([row["fcff_eur_m"] for row in forecast_records], dtype=float)
    valuation = calculate_dcf(
        fcff,
        wacc,
        float(wacc_inputs["terminal_growth"]),
        claims,
        diluted_shares,
    )
    dcf_values = {
        "wacc": wacc,
        "terminal_growth": float(wacc_inputs["terminal_growth"]),
        "pv_forecast_fcff": valuation.pv_forecast_fcff,
        "terminal_value": valuation.terminal_value,
        "pv_terminal_value": valuation.pv_terminal_value,
        "enterprise_value": valuation.enterprise_value,
        "equity_value": valuation.equity_value,
        "value_per_share": valuation.value_per_share,
    }
    assumption_sources = {
        "risk_free_rate": ("Illustrative workbook input; no dated market source", ""),
        "equity_risk_premium": ("Illustrative workbook input; no dated market source", ""),
        "beta": ("Illustrative workbook input; no dated market source", ""),
        "pre_tax_cost_of_debt": ("Illustrative workbook input; no dated market source", ""),
        "tax_rate": ("Illustrative forecast assumption", ""),
        "equity_value_eur_m": ("Illustrative workbook input; no dated market source", ""),
        "gross_debt_eur_m": (OFFICIAL_FINANCIAL_DOCUMENTS_URL, "2025-12-31"),
        "lease_debt_eur_m": (OFFICIAL_FINANCIAL_DOCUMENTS_URL, "2025-12-31"),
        "terminal_growth": ("Illustrative workbook input; no dated market source", ""),
        "cost_of_equity": ("Derived from illustrative CAPM inputs", ""),
        "after_tax_cost_of_debt": ("Derived from illustrative debt cost and tax inputs", ""),
    }
    assumption_records = []
    for name, value in wacc_inputs.items():
        source, observation_date = assumption_sources[name]
        assumption_records.append(
            {
                "assumption": name,
                "value": float(value),
                "data_status": "illustrative_assumption" if "Illustrative" in source else "reported_or_derived",
                "source": source,
                "observation_date": observation_date,
            }
        )
    for name, value in {
        "net_debt_and_other_claims_eur_m": claims,
        "diluted_shares_m": diluted_shares,
        "python_wacc": wacc,
        "python_terminal_value_eur_m": valuation.terminal_value,
        "python_enterprise_value_eur_m": valuation.enterprise_value,
        "python_equity_value_eur_m": valuation.equity_value,
        "python_value_per_share_eur": valuation.value_per_share,
    }.items():
        assumption_records.append(
            {
                "assumption": name,
                "value": float(value),
                "data_status": "derived_model_output",
                "source": "Calculated from workbook inputs and Python model",
                "observation_date": "2025-12-31",
            }
        )
    assumptions = pd.DataFrame(assumption_records)

    scenario_ws = value_book["Scenario Analysis"]
    scenario_fcff = _scenario_section(scenario_ws, "FCFF Forecast")
    scenario_inputs = []
    for case in ("Bear", "Base", "Bull"):
        inputs_column = {"Bear": 2, "Base": 3, "Bull": 4}[case]
        scenario_wacc = float(scenario_ws.cell(_find_row(scenario_ws, "WACC"), inputs_column).value)
        scenario_growth = float(
            scenario_ws.cell(_find_row(scenario_ws, "Terminal Growth"), inputs_column).value
        )
        flows = scenario_fcff[case].to_numpy(dtype=float)
        result = calculate_dcf(flows, scenario_wacc, scenario_growth, claims, diluted_shares)
        scenario_inputs.append(
            {
                "scenario": case,
                "wacc": scenario_wacc,
                "terminal_growth": scenario_growth,
                "pv_forecast_fcff_eur_m": result.pv_forecast_fcff,
                "terminal_value_eur_m": result.terminal_value,
                "pv_terminal_value_eur_m": result.pv_terminal_value,
                "enterprise_value_eur_m": result.enterprise_value,
                "equity_value_eur_m": result.equity_value,
                "value_per_share_eur": result.value_per_share,
            }
        )
    scenarios = pd.DataFrame(scenario_inputs)
    scenarios["data_status"] = "illustrative_scenario"

    assumptions_ws = value_book["Assumptions"]
    growth_row = _find_row(assumptions_ws, "Revenue Growth")
    recurring_margin_row = _find_row(assumptions_ws, "Recurring Operating Margin")
    other_expense_row = _find_row(assumptions_ws, "Other Operating Expense / Revenue")
    da_row = _find_row(assumptions_ws, "D&A / Revenue")
    capex_row = _find_row(assumptions_ws, "Capex / Revenue")
    forecast_columns = range(2, 7)
    growth = np.array([assumptions_ws.cell(growth_row, col).value for col in forecast_columns], dtype=float)
    recurring_margins = np.array([assumptions_ws.cell(recurring_margin_row, col).value for col in forecast_columns], dtype=float)
    other_expense_rates = np.array([assumptions_ws.cell(other_expense_row, col).value for col in forecast_columns], dtype=float)
    da_rates = np.array([assumptions_ws.cell(da_row, col).value for col in forecast_columns], dtype=float)
    capex_rates = np.array([assumptions_ws.cell(capex_row, col).value for col in forecast_columns], dtype=float)
    wc_ratios = np.array([_series(wc_ws, "Working Capital / Revenue")[year] for year in range(2026, 2031)])
    monte_carlo_inputs = {
        "starting_revenue": float(_series(hist_ws, "Revenue")[2025]),
        "starting_working_capital": float(_series(wc_ws, "Operating Working Capital")[2025]),
        "base_growth": growth,
        "recurring_margins": recurring_margins,
        "other_operating_expense_rates": other_expense_rates,
        "tax_rate": float(_value(assumptions_ws, "Effective Tax Rate")),
        "da_rates": da_rates,
        "capex_rates": capex_rates,
        "working_capital_revenue_ratios": wc_ratios,
        "claims": claims,
        "diluted_shares_m": diluted_shares,
        "base_wacc": wacc,
        "base_terminal_growth": float(wacc_inputs["terminal_growth"]),
        "iterations": 10_000,
        "seed": 42,
    }
    simulations = pd.DataFrame(
        run_monte_carlo(**monte_carlo_inputs, shock_structure="persistent")
        + run_monte_carlo(**monte_carlo_inputs, shock_structure="annual_independent")
    )
    simulations["data_status"] = "illustrative_simulation"

    sensitivity_records = []
    for sens_row in range(2, value_book["Sensitivity Analysis"].max_row + 1):
        sens_wacc = value_book["Sensitivity Analysis"].cell(sens_row, 1).value
        if not isinstance(sens_wacc, (int, float)):
            continue
        for sens_col in range(2, value_book["Sensitivity Analysis"].max_column + 1):
            growth_rate = value_book["Sensitivity Analysis"].cell(1, sens_col).value
            value = value_book["Sensitivity Analysis"].cell(sens_row, sens_col).value
            if isinstance(growth_rate, (int, float)) and isinstance(value, (int, float)):
                python_value = calculate_dcf(
                    fcff,
                    float(sens_wacc),
                    float(growth_rate),
                    claims,
                    diluted_shares,
                ).value_per_share
                sensitivity_records.append(
                    {
                        "wacc": float(sens_wacc),
                        "terminal_growth": float(growth_rate),
                        "value_per_share_eur": python_value,
                        "excel_value_per_share_eur": float(value),
                        "python_minus_excel_eur": python_value - float(value),
                    }
                )
    sensitivity = pd.DataFrame(sensitivity_records)

    official_verification_status = official_source_verification["status"]
    audit_summary["official_source_verification"] = {
        "source_url": OFFICIAL_FINANCIAL_DOCUMENTS_URL,
        "numeric_comparisons_passed": int((official_verification_status == "verified").sum()),
        "numeric_comparisons_failed": int((official_verification_status == "mismatch").sum()),
        "not_in_workbook": int(
            (official_verification_status == "not available in supplied workbook").sum()
        ),
        "unverified_assumptions": int(
            (official_verification_status == "illustrative; not independently verifiable").sum()
        ),
    }
    audit_summary["findings"] = [
        {
            "severity": "data_limitation",
            "finding": "2023 detailed financial statements and segment revenue are not provided; historical summary coverage begins in 2023 and segment coverage begins in 2024.",
        },
        {
            "severity": "source_reconciled",
            "finding": "The apparent historical operating free cash flow gap is fully reconciled by lease-liability repayments omitted from the workbook's simplified cash-flow bridge; the reported figures match LVMH's official reconciliation for 2023–2025.",
            "observations": fcf_reconciliation.to_dict("records"),
        },
        {
            "severity": "assumption_limitation",
            "finding": "Market-derived WACC inputs, illustrative equity value, and terminal growth have no reliable dated market source and remain illustrative. Lease liabilities are included in WACC weights and deducted once in the equity bridge; lease principal is excluded from FCFF and future lease additions are not forecast.",
        },
        {
            "severity": "forecast_limitation",
            "finding": "The simplified forecast holds gross debt and other liabilities constant, assumes 50% dividend payout, and has no other asset movements; forecast cash accumulation is mechanically sensitive to these assumptions.",
        },
        {
            "severity": "forecast_limitation",
            "finding": "Forecast net debt is a gross-debt-less-cash proxy; LVMH's reported definition also includes current financial assets and derivative values, so the forecast is not directly comparable to reported net financial debt.",
        },
    ]

    validation_records: list[dict[str, Any]] = []

    def check(
        name: str,
        actual: float | bool | str,
        expected: float | bool | str,
        tolerance: float = 1e-6,
    ) -> None:
        if isinstance(expected, (bool, str)):
            passed = bool(actual == expected)
        else:
            passed = math.isclose(
                float(actual), float(expected), rel_tol=0, abs_tol=tolerance
            )
        validation_records.append(
            {
                "check": name,
                "actual": actual,
                "expected": expected,
                "passed": passed,
                "category": (
                    "source_verification"
                    if name.startswith("Official source comparison:")
                    else "arithmetic_reconciliation"
                ),
            }
        )

    for row in official_source_verification.loc[
        official_source_verification["status"] == "verified"
    ].to_dict("records"):
        check(
            f"Official source comparison: {row['year']} {row['metric']}",
            float(row["workbook_value"]),
            float(row["official_value"]),
            0.01,
        )
    check(
        "No official-source comparison mismatches",
        int((official_source_verification["status"] == "mismatch").sum()),
        0,
    )
    for row in fcf_reconciliation.to_dict("records"):
        check(
            f"{row['year']} official operating FCF reconciliation",
            row["calculated_operating_fcf_eur_m"],
            row["reported_operating_fcf_eur_m"],
            0.01,
        )

    for year_row in historical.to_dict("records"):
        check(
            f"{year_row['year']} historical gross profit",
            year_row["gross_profit_eur_m"],
            year_row["revenue_eur_m"] - year_row["cost_of_goods_sold_eur_m"],
        )
    income_statement_ws = value_book["Income Statement"]
    for year in range(2024, 2031):
        arithmetic_checks = (
            (
                "Gross profit arithmetic",
                "Gross Profit",
                _series(income_statement_ws, "Revenue")[year]
                - _series(income_statement_ws, "Cost of Sales")[year],
            ),
            (
                "EBIT arithmetic",
                "Operating Profit (EBIT)",
                _series(income_statement_ws, "Recurring Operating Profit")[year]
                + _series(income_statement_ws, "Other Operating Income / Expenses (Net)")[year],
            ),
            (
                "Profit before tax arithmetic",
                "Profit Before Tax",
                _series(income_statement_ws, "Operating Profit (EBIT)")[year]
                - _series(income_statement_ws, "Net Financial Expense")[year],
            ),
            (
                "Net profit arithmetic",
                "Net Profit",
                _series(income_statement_ws, "Profit Before Tax")[year]
                - _series(income_statement_ws, "Income Tax Expense")[year],
            ),
            (
                "Group profit arithmetic",
                "Net Profit - Group Share",
                _series(income_statement_ws, "Net Profit")[year]
                - _series(income_statement_ws, "Non-controlling Interests")[year],
            ),
        )
        for description, label, expected in arithmetic_checks:
            check(f"{year} {description}", _series(income_statement_ws, label)[year], expected)
    revenue_series = _series(segment_ws, "Total Revenue")
    for year in range(2024, 2031):
        segment_total = float(segments.loc[segments.year == year, "revenue_eur_m"].sum())
        check(f"{year} segment revenue reconciliation", segment_total, revenue_series[year], 1e-6)
    check("WACC versus Excel cached output", wacc, float(_value(wacc_ws, "WACC")), 1e-10)
    for name in (
        "Terminal Value",
        "PV of Terminal Value",
        "PV of Forecast Cash Flows",
        "Enterprise Value",
        "Illustrative Equity Value",
        "Illustrative Value Per Share (EUR)",
    ):
        python_key = {
            "Terminal Value": "terminal_value",
            "PV of Terminal Value": "pv_terminal_value",
            "PV of Forecast Cash Flows": "pv_forecast_fcff",
            "Enterprise Value": "enterprise_value",
            "Illustrative Equity Value": "equity_value",
            "Illustrative Value Per Share (EUR)": "value_per_share",
        }[name]
        check(
            f"Python versus Excel DCF: {name}",
            dcf_values[python_key],
            float(_value(dcf_ws, name)),
            1e-6,
        )
    scenario_summary_labels = {
        "pv_forecast_fcff_eur_m": "PV of Forecast FCFF",
        "terminal_value_eur_m": "Terminal Value",
        "pv_terminal_value_eur_m": "PV of Terminal Value",
        "enterprise_value_eur_m": "Enterprise Value",
        "equity_value_eur_m": "Equity Value",
        "value_per_share_eur": "Implied Share Price",
    }
    for scenario_index, case in enumerate(("Bear", "Base", "Bull"), start=2):
        scenario_result = scenarios.loc[scenarios.scenario == case].iloc[0]
        for field, label in scenario_summary_labels.items():
            check(
                f"Python versus Excel {case} scenario: {label}",
                float(scenario_result[field]),
                float(scenario_ws.cell(_find_row(scenario_ws, label), scenario_index).value),
                1e-6,
            )
    check("Excel WACC check", _value(wacc_ws, "WACC Check"), "PASS")
    check(
        "Excel overall reconciliation check",
        _value(value_book["Model Checks"], "Overall Reconciliation"),
        "PASS",
    )
    check(
        "Excel scenario reconciliation check",
        _value(value_book["Model Checks"], "Scenario reconciliation"),
        "PASS",
    )
    check(
        "All workbook formulas have cached values",
        audit_summary["formulas_missing_cached_value"],
        0,
    )
    check("No cached Excel formula errors", audit_summary["cached_formula_errors"], 0)
    check("No broken formula references", audit_summary["formula_reference_errors"], 0)
    for year, value in _series(value_book["Balance Sheet"], "Balance Sheet Check").items():
        check(f"{year} balance sheet balances", value, 0, 1e-6)
    debt_schedule = value_book["Debt Schedule"]
    lease_opening = _series(debt_schedule, "Opening Lease Liabilities")
    lease_repayments = _series(debt_schedule, "Lease Liability Repayments")
    lease_additions = _series(debt_schedule, "Lease Additions and Other Movements")
    lease_closing = _series(debt_schedule, "Closing Lease Liabilities")
    cash_flow_statement = value_book["Cash Flow Statement"]
    cash_opening = _series(cash_flow_statement, "Opening Cash Balance")
    cash_change = _series(cash_flow_statement, "Net Change in Cash")
    cash_closing = _series(cash_flow_statement, "Closing Cash Balance")
    cash_after_capex = _series(cash_flow_statement, "Cash Flow After Operating Investment")
    dividends = _series(cash_flow_statement, "Dividend Distributions")
    debt_issuance = _series(cash_flow_statement, "Net Debt Issuance / Repayment")
    cash_lease_repayments = _series(
        cash_flow_statement, "Lease Liability Repayments (financing cash flow)"
    )
    reported_lease_balance = _series(value_book["Balance Sheet"], "Lease Liabilities")
    reported_cash_balance = _series(value_book["Balance Sheet"], "Cash and Cash Equivalents")
    forecast_gross_debt = _series(value_book["Balance Sheet"], "Gross Financial Debt")
    forecast_net_debt = _series(debt_schedule, "net financial debt (reported / forecast proxy)")
    for year in range(2026, 2031):
        check(
            f"{year} lease liability roll-forward",
            lease_closing[year],
            lease_opening[year] + lease_repayments[year] + lease_additions[year],
            0.01,
        )
        check(
            f"{year} balance sheet lease liabilities",
            reported_lease_balance[year],
            lease_closing[year],
            0.01,
        )
        check(
            f"{year} lease repayment cash-flow link",
            cash_lease_repayments[year],
            lease_repayments[year],
            0.01,
        )
        check(
            f"{year} cash flow movement",
            cash_change[year],
            cash_after_capex[year]
            - dividends[year]
            + debt_issuance[year]
            + cash_lease_repayments[year],
            0.01,
        )
        check(
            f"{year} cash balance roll-forward",
            cash_closing[year],
            cash_opening[year] + cash_change[year],
            0.01,
        )
        check(
            f"{year} balance-sheet cash link",
            reported_cash_balance[year],
            cash_closing[year],
            0.01,
        )
        check(
            f"{year} forecast net-debt proxy",
            forecast_net_debt[year],
            forecast_gross_debt[year] - reported_cash_balance[year],
            0.01,
        )
        check(
            f"{year} lease repayment is not greater than opening lease debt",
            abs(lease_repayments[year]) <= lease_opening[year],
            True,
        )
    for row in sensitivity.to_dict("records"):
        check(
            f"Python versus Excel sensitivity: WACC {row['wacc']:.1%}, growth {row['terminal_growth']:.1%}",
            row["value_per_share_eur"],
            row["excel_value_per_share_eur"],
            1e-6,
        )
    check("Monte Carlo simulation count", len(simulations), 20_000)
    for structure in ("persistent", "annual_independent"):
        check(
            f"Monte Carlo {structure} simulation count",
            int((simulations["shock_structure"] == structure).sum()),
            10_000,
        )
    check("Monte Carlo values are finite", bool(np.isfinite(simulations["value_per_share_eur"]).all()), True)
    validation = pd.DataFrame(validation_records)
    validation_summary = (
        validation.groupby("category", as_index=False)
        .agg(checks=("passed", "size"), passed=("passed", "sum"))
    )
    validation_summary["failed"] = validation_summary["checks"] - validation_summary["passed"]
    validation_summary["status"] = np.where(
        validation_summary["failed"] == 0, "passed", "review_required"
    )
    economic_model_review = pd.DataFrame(
        [
            {
                "topic": "Market-derived WACC assumptions",
                "assessment": "Illustrative only; no reliable dated market source was available.",
                "status": "disclosed_limitation",
            },
            {
                "topic": "IFRS 16 lease treatment",
                "assessment": "Lease debt is included in WACC weights and deducted once in the equity bridge. Lease principal is financing cash flow.",
                "status": "aligned_with_simplified_forecast",
            },
            {
                "topic": "Forecast lease additions",
                "assessment": "No lease originations or remeasurements are forecast; annual principal repayment is held at the 2025 reported amount.",
                "status": "disclosed_limitation",
            },
            {
                "topic": "D&A forecast",
                "assessment": "The historical add-back combines D&A and provisions with right-of-use depreciation; forecast ratio remains illustrative.",
                "status": "disclosed_limitation",
            },
            {
                "topic": "Forecast net financial debt",
                "assessment": "Gross debt less cash proxy; excludes financial assets and derivatives in LVMH's reported definition.",
                "status": "disclosed_limitation",
            },
            {
                "topic": "Share-count denominator",
                "assessment": "Official 2025 diluted weighted-average shares used as a proxy, not a point-in-time diluted count.",
                "status": "disclosed_limitation",
            },
        ]
    )

    _save_csv(historical, ROOT / "data" / "historical_financials.csv")
    _save_csv(segments, ROOT / "data" / "segment_revenue.csv")
    _save_csv(forecast, ROOT / "data" / "financial_forecasts.csv")
    _save_csv(ratios, ROOT / "data" / "financial_ratios.csv")
    _save_csv(assumptions, ROOT / "data" / "valuation_assumptions.csv")
    _save_csv(scenarios, ROOT / "data" / "scenario_analysis.csv")
    _save_csv(simulations, ROOT / "data" / "monte_carlo_results.csv")
    _save_csv(sensitivity, ROOT / "data" / "sensitivity_analysis.csv")
    _save_csv(fcf_reconciliation, ROOT / "data" / "official_fcf_reconciliation.csv")
    _save_csv(
        official_source_verification,
        ROOT / "outputs" / "official_source_verification.csv",
    )
    _save_csv(validation, ROOT / "outputs" / "model_validation.csv")
    _save_csv(validation_summary, ROOT / "outputs" / "validation_summary.csv")
    _save_csv(economic_model_review, ROOT / "outputs" / "economic_model_review.csv")
    monte_carlo_summary = (
        simulations.groupby("shock_structure", as_index=False)
        .agg(
            iterations=("value_per_share_eur", "count"),
            mean_eur_per_share=("value_per_share_eur", "mean"),
            median_eur_per_share=("value_per_share_eur", "median"),
            p05_eur_per_share=("value_per_share_eur", lambda values: values.quantile(0.05)),
            p95_eur_per_share=("value_per_share_eur", lambda values: values.quantile(0.95)),
        )
    )
    _save_csv(monte_carlo_summary, ROOT / "outputs" / "monte_carlo_summary.csv")

    _make_database(
        ROOT / "data" / "lvmh_financials.sqlite",
        historical,
        segments,
        forecast,
        ratios,
        assumptions,
        scenarios,
        simulations,
        fcf_reconciliation,
    )
    _build_charts(historical, segments, sensitivity, simulations)
    _write_report(
        historical,
        segments,
        forecast,
        ratios,
        dcf_values,
        scenarios,
        simulations,
        validation,
        audit_summary,
        fcf_reconciliation,
        official_source_verification,
    )
    result = {
        "workbook_audit": audit_summary,
        "validation_passed": int(validation["passed"].sum()),
        "validation_total": len(validation),
        "validation_failures": validation.loc[~validation["passed"]].to_dict("records"),
        "wacc": wacc,
        "enterprise_value_eur_m": valuation.enterprise_value,
        "equity_value_eur_m": valuation.equity_value,
        "value_per_share_eur": valuation.value_per_share,
        "monte_carlo_count": len(simulations),
        "monte_carlo_summary": {
            str(structure): {
                "iterations": int(len(group)),
                "p05_eur_per_share": float(group.value_per_share_eur.quantile(0.05)),
                "median_eur_per_share": float(group.value_per_share_eur.median()),
                "p95_eur_per_share": float(group.value_per_share_eur.quantile(0.95)),
            }
            for structure, group in simulations.groupby("shock_structure")
        },
    }
    (ROOT / "outputs" / "workbook_audit.json").write_text(
        json.dumps(audit_summary, indent=2), encoding="utf-8"
    )
    (ROOT / "outputs" / "analysis_summary.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    formula_book.close()
    value_book.close()
    return result


if __name__ == "__main__":
    summary = build()
    print(json.dumps(summary, indent=2))
