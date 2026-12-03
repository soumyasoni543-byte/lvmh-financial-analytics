"""Institutional-style Streamlit dashboard for the LVMH financial case study."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from models.dcf import calculate_dcf, build_sensitivity_table  # noqa: E402

NAVY = "#13263F"
BLUE = "#46617F"
CHAMPAGNE = "#C4A875"
SAND = "#E8DFD0"
INK = "#26384B"
MUTED = "#667689"
PAPER = "#F7F8FA"
WHITE = "#FFFFFF"
GREEN = "#547564"

st.set_page_config(
    page_title="LVMH | Equity Research",
    page_icon="L",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    f"""
    <style>
    :root {{
        --navy: {NAVY}; --champagne: {CHAMPAGNE}; --paper: {PAPER};
        --ink: {INK}; --muted: {MUTED};
    }}
    .stApp {{ background: var(--paper); color: var(--ink); }}
    [data-testid="stHeader"] {{ background: rgba(247,248,250,0.94); }}
    [data-testid="stSidebar"] {{ background: {NAVY}; }}
    [data-testid="stSidebar"] * {{ color: #F7F8FA; }}
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{ color: #D7DEE8; }}
    h1, h2, h3 {{ color: {NAVY}; letter-spacing: -0.02em; }}
    h1 {{ font-size: 2rem; }}
    .hero {{
        background: linear-gradient(110deg, {NAVY}, #203B5A);
        border: 1px solid #2B4562; border-radius: 12px; color: white;
        padding: 1.3rem 1.6rem; margin: 0.3rem 0 1.2rem 0;
    }}
    .hero-kicker {{
        color: {CHAMPAGNE}; font-size: 0.72rem; font-weight: 700;
        letter-spacing: 0.16em; text-transform: uppercase;
    }}
    .hero-title {{ color: white; font-size: 1.8rem; font-weight: 650; margin: 0.25rem 0; }}
    .hero-copy {{ color: #D7DEE8; font-size: 0.9rem; margin: 0; }}
    div[data-testid="stMetric"] {{
        background: {WHITE}; border: 1px solid #E1E6EC; border-top: 3px solid {CHAMPAGNE};
        border-radius: 9px; padding: 0.85rem 1rem; box-shadow: 0 2px 8px rgba(19,38,63,0.04);
    }}
    div[data-testid="stMetricLabel"] p {{ color: {MUTED}; font-size: 0.78rem; }}
    div[data-testid="stMetricValue"] {{ color: {NAVY}; font-weight: 650; }}
    button[data-baseweb="tab"] {{ color: {MUTED}; font-weight: 600; }}
    button[data-baseweb="tab"][aria-selected="true"] {{
        color: {NAVY}; border-bottom-color: {CHAMPAGNE};
    }}
    div[data-testid="stDownloadButton"] button {{
        background: {NAVY}; border: 1px solid {NAVY}; color: white; border-radius: 6px;
    }}
    div[data-testid="stDownloadButton"] button:hover {{
        background: {BLUE}; border-color: {BLUE}; color: white;
    }}
    .section-note {{
        background: #F0ECE4; border-left: 3px solid {CHAMPAGNE}; border-radius: 4px;
        color: {INK}; padding: 0.7rem 0.9rem; font-size: 0.87rem;
    }}
    .source-line {{ color: {MUTED}; font-size: 0.78rem; }}
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_data() -> dict[str, pd.DataFrame]:
    tables = {}
    with sqlite3.connect(ROOT / "data" / "lvmh_financials.sqlite") as connection:
        for name in (
            "historical_financials",
            "segment_revenue",
            "financial_forecasts",
            "financial_ratios",
            "valuation_assumptions",
            "scenario_results",
            "monte_carlo_results",
            "official_fcf_reconciliation",
        ):
            tables[name] = pd.read_sql_query(f"SELECT * FROM {name}", connection)
    return tables


def assumption(tables: dict[str, pd.DataFrame], name: str) -> float:
    rows = tables["valuation_assumptions"].set_index("assumption")
    return float(rows.loc[name, "value"])


def format_eur_m(value: float) -> str:
    return f"EUR {value:,.0f}m"


def format_percent(value: float) -> str:
    return f"{value:.1%}"


def download_frame(
    frame: pd.DataFrame, label: str, file_name: str, key: str
) -> None:
    st.download_button(
        label=label,
        data=frame.to_csv(index=False).encode("utf-8"),
        file_name=file_name,
        mime="text/csv",
        key=key,
    )


def style_figure(figure: go.Figure, height: int = 390) -> go.Figure:
    figure.update_layout(
        template="plotly_white",
        height=height,
        paper_bgcolor=WHITE,
        plot_bgcolor=WHITE,
        font={"family": "Arial, sans-serif", "color": INK, "size": 12},
        title_font={"color": NAVY, "size": 17},
        legend_title_text="",
        margin={"l": 18, "r": 18, "t": 58, "b": 18},
        hoverlabel={"bgcolor": WHITE, "font_color": NAVY},
    )
    figure.update_xaxes(showgrid=False, linecolor="#D9E0E7")
    figure.update_yaxes(gridcolor="#E9EDF1", zerolinecolor="#D9E0E7")
    return figure


try:
    data = load_data()
except (OSError, sqlite3.Error) as error:
    st.error(
        "Could not load the generated analytics database at "
        "`data/lvmh_financials.sqlite`. Ensure the database is included in the "
        "deployment repository. The dashboard does not require the source Excel workbook. "
        f"Details: {error}"
    )
    st.stop()

historical = data["historical_financials"].sort_values("year")
segments = data["segment_revenue"].sort_values(["year", "segment"])
forecast = data["financial_forecasts"].sort_values("year")
scenarios = data["scenario_results"]
simulations = data["monte_carlo_results"]
fcf_reconciliation = data["official_fcf_reconciliation"].sort_values("year")
fcff = forecast["fcff_eur_m"].to_numpy()
claims = assumption(data, "net_debt_and_other_claims_eur_m")
shares = assumption(data, "diluted_shares_m")
base_wacc = assumption(data, "python_wacc")
base_growth = assumption(data, "terminal_growth")
base_valuation = calculate_dcf(fcff, base_wacc, base_growth, claims, shares)
latest = historical.iloc[-1]
prior = historical.iloc[-2]
final_forecast = forecast.iloc[-1]

st.markdown(
    """
    <div class="hero">
      <div class="hero-kicker">Public financial analytics | LVMH case study</div>
      <div class="hero-title">LVMH | Financial Analytics</div>
      <p class="hero-copy">Reported financials, five-year illustrative forecast and DCF valuation</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.caption(
    "Valuation date: 31 December 2025 | EUR millions unless stated otherwise | "
    "Forecasts and valuation assumptions are illustrative, not company guidance."
)

st.sidebar.markdown("## LVMH")
st.sidebar.markdown("**Equity research case study**")
st.sidebar.markdown("---")
st.sidebar.markdown("**Data basis**")
st.sidebar.caption("2023-2025 reported history; 2026-2030 illustrative forecast")
st.sidebar.markdown("**Official source review**")
st.sidebar.caption("Historical summary and segment actuals cross-checked to LVMH 2025 Financial Documents.")
st.sidebar.markdown("**Model status**")
st.sidebar.caption("Generated datasets power the dashboard; valuation inputs remain illustrative.")
st.sidebar.markdown("---")
st.sidebar.caption("Financial case study for education; not investment advice.")

overview, performance, segment_tab, forecast_tab, valuation_tab, risk_tab, downloads = st.tabs(
    [
        "Executive overview",
        "Historical performance",
        "Business segments",
        "Forecast",
        "DCF valuation",
        "Scenarios & risk",
        "Downloads",
    ]
)

with overview:
    yoy_revenue = latest.revenue_eur_m / prior.revenue_eur_m - 1
    yoy_fcf = (
        latest.operating_free_cash_flow_eur_m / prior.operating_free_cash_flow_eur_m - 1
    )
    kpis = st.columns(5)
    kpis[0].metric("2025 Revenue", format_eur_m(latest.revenue_eur_m), format_percent(yoy_revenue))
    kpis[1].metric(
        "Recurring operating margin",
        format_percent(latest.recurring_operating_profit_eur_m / latest.revenue_eur_m),
    )
    kpis[2].metric(
        "Operating free cash flow",
        format_eur_m(latest.operating_free_cash_flow_eur_m),
        format_percent(yoy_fcf),
    )
    kpis[3].metric(
        "Net financial debt",
        format_eur_m(latest.net_financial_debt_eur_m),
        format_eur_m(latest.net_financial_debt_eur_m - prior.net_financial_debt_eur_m),
        delta_color="inverse",
    )
    kpis[4].metric("Illustrative DCF/share", f"EUR {base_valuation.value_per_share:,.2f}")

    st.markdown(
        '<div class="section-note">Official reported history is separated from illustrative forecasts. '
        'The 2025 revenue decline and lower recurring margin coexist with increased operating '
        'free cash flow and lower reported net financial debt.</div>',
        unsafe_allow_html=True,
    )
    st.subheader("Reported history versus illustrative forecast")
    actual = historical[
        ["year", "revenue_eur_m", "recurring_operating_profit_eur_m", "net_profit_eur_m"]
    ].copy()
    actual["data_status"] = "Reported actual"
    projected = forecast[
        ["year", "revenue_eur_m", "recurring_operating_profit_eur_m", "net_profit_eur_m"]
    ].copy()
    projected["data_status"] = "Illustrative forecast"
    comparison = pd.concat([actual, projected], ignore_index=True)
    comparison = comparison.rename(
        columns={
            "revenue_eur_m": "Revenue",
            "recurring_operating_profit_eur_m": "Recurring operating profit",
            "net_profit_eur_m": "Net profit",
        }
    )
    comparison_long = comparison.melt(
        id_vars=["year", "data_status"],
        value_vars=["Revenue", "Recurring operating profit", "Net profit"],
        var_name="measure",
        value_name="EUR million",
    )
    chart = px.line(
        comparison_long,
        x="year",
        y="EUR million",
        color="measure",
        line_dash="data_status",
        markers=True,
        color_discrete_map={
            "Revenue": NAVY,
            "Recurring operating profit": BLUE,
            "Net profit": CHAMPAGNE,
        },
        hover_data={"data_status": True, "EUR million": ":,.0f"},
    )
    chart.update_layout(title="Historical versus forecast financial trajectory")
    st.plotly_chart(style_figure(chart), width="stretch")
    st.dataframe(comparison, width="stretch", hide_index=True)

with performance:
    st.subheader("Historical performance and cash flow")
    actual_years = sorted(historical["year"].astype(int).unique().tolist())
    selected_years = st.multiselect(
        "Historical periods", actual_years, default=actual_years, key="history_years"
    )
    selected_history = historical[historical["year"].isin(selected_years)]
    metric_names = {
        "revenue_eur_m": "Revenue",
        "recurring_operating_profit_eur_m": "Recurring operating profit",
        "net_profit_eur_m": "Net profit",
    }
    performance_long = selected_history.melt(
        id_vars="year",
        value_vars=list(metric_names),
        var_name="measure",
        value_name="EUR million",
    )
    performance_long["measure"] = performance_long["measure"].map(metric_names)
    performance_chart = px.line(
        performance_long,
        x="year",
        y="EUR million",
        color="measure",
        markers=True,
        color_discrete_map={
            "Revenue": NAVY,
            "Recurring operating profit": BLUE,
            "Net profit": CHAMPAGNE,
        },
    )
    performance_chart.update_layout(title="Reported income statement")
    st.plotly_chart(style_figure(performance_chart), width="stretch")

    margins = selected_history[["year", "revenue_eur_m", "gross_profit_eur_m"]].copy()
    margins["Gross margin"] = selected_history["gross_profit_eur_m"] / selected_history["revenue_eur_m"]
    margins["Recurring operating margin"] = (
        selected_history["recurring_operating_profit_eur_m"] / selected_history["revenue_eur_m"]
    )
    margins["Net margin"] = selected_history["net_profit_eur_m"] / selected_history["revenue_eur_m"]
    margin_chart = px.line(
        margins,
        x="year",
        y=["Gross margin", "Recurring operating margin", "Net margin"],
        markers=True,
        color_discrete_sequence=[NAVY, BLUE, CHAMPAGNE],
    )
    margin_chart.update_layout(title="Profitability and margins", yaxis_tickformat=".0%")
    st.plotly_chart(style_figure(margin_chart), width="stretch")

    st.subheader("Official operating free cash flow reconciliation")
    st.caption(
        "Lease-liability repayments explain the difference between cash flow after "
        "operating investment and LVMH's reported operating free cash flow."
    )
    st.dataframe(fcf_reconciliation, width="stretch", hide_index=True)
    download_frame(
        fcf_reconciliation,
        "Download official FCF bridge",
        "lvmh_official_fcf_reconciliation.csv",
        "download_fcf_history",
    )

with segment_tab:
    st.subheader("Business-group revenue")
    st.caption(
        "Actuals for 2024-2025 are checked to LVMH's 2025 Financial Documents. Forecasts are derived from "
        "model growth assumptions. The official label for Other Activities includes eliminations."
    )
    available_years = sorted(segments["year"].astype(int).unique().tolist())
    selected_segment_years = st.multiselect(
        "Years", available_years, default=[year for year in available_years if year in (2024, 2025, 2026, 2030)],
        key="segment_years",
    )
    selected_segments = segments[segments["year"].isin(selected_segment_years)]
    segment_chart = px.bar(
        selected_segments,
        x="year",
        y="revenue_eur_m",
        color="segment",
        barmode="stack",
        color_discrete_sequence=[NAVY, BLUE, CHAMPAGNE, "#8190A1", "#B6A58A", GREEN],
    )
    segment_chart.update_layout(title="Revenue mix by business group", yaxis_title="EUR million")
    st.plotly_chart(style_figure(segment_chart), width="stretch")
    growth = selected_segments.dropna(subset=["yoy_growth"])
    growth_chart = px.line(
        growth,
        x="year",
        y="yoy_growth",
        color="segment",
        markers=True,
        color_discrete_sequence=[NAVY, BLUE, CHAMPAGNE, "#8190A1", "#B6A58A", GREEN],
    )
    growth_chart.update_layout(title="Business-group year-over-year growth", yaxis_tickformat=".0%")
    st.plotly_chart(style_figure(growth_chart), width="stretch")
    st.dataframe(
        selected_segments.pivot(index="segment", columns="year", values="revenue_eur_m").round(1),
        width="stretch",
    )
    download_frame(
        selected_segments,
        "Download selected segment data",
        "lvmh_segment_revenue.csv",
        "download_segments",
    )

with forecast_tab:
    st.subheader("Five-year illustrative forecast")
    st.markdown(
        '<div class="section-note">Forecast values are mechanical outputs of model assumptions, '
        'not LVMH guidance. Actuals and forecasts use different line styles in the charts.</div>',
        unsafe_allow_html=True,
    )
    forecast_kpis = st.columns(4)
    forecast_kpis[0].metric(
        "2030 Revenue",
        format_eur_m(final_forecast.revenue_eur_m),
        f"{(final_forecast.revenue_eur_m / latest.revenue_eur_m) ** (1 / 5) - 1:.1%} CAGR",
    )
    forecast_kpis[1].metric(
        "2030 Recurring operating profit",
        format_eur_m(final_forecast.recurring_operating_profit_eur_m),
    )
    forecast_kpis[2].metric(
        "2030 Recurring operating margin",
        format_percent(
            final_forecast.recurring_operating_profit_eur_m / final_forecast.revenue_eur_m
        ),
    )
    forecast_kpis[3].metric("2030 FCFF", format_eur_m(final_forecast.fcff_eur_m))

    forecast_actuals = historical[
        ["year", "revenue_eur_m", "recurring_operating_profit_eur_m", "net_profit_eur_m"]
    ].copy()
    forecast_actuals["data_status"] = "Reported actual"
    forecast_projection = forecast[
        ["year", "revenue_eur_m", "recurring_operating_profit_eur_m", "net_profit_eur_m"]
    ].copy()
    forecast_projection["data_status"] = "Illustrative forecast"
    forecast_comparison = pd.concat(
        [forecast_actuals, forecast_projection], ignore_index=True
    ).melt(
        id_vars=["year", "data_status"],
        var_name="measure",
        value_name="EUR million",
    )
    forecast_comparison["measure"] = forecast_comparison["measure"].map(
        {
            "revenue_eur_m": "Revenue",
            "recurring_operating_profit_eur_m": "Recurring operating profit",
            "net_profit_eur_m": "Net profit",
        }
    )
    forecast_chart = px.line(
        forecast_comparison,
        x="year",
        y="EUR million",
        color="measure",
        line_dash="data_status",
        markers=True,
        color_discrete_map={
            "Revenue": NAVY,
            "Recurring operating profit": BLUE,
            "Net profit": CHAMPAGNE,
        },
    )
    forecast_chart.update_layout(title="Reported actuals and forecast by financial measure")
    st.plotly_chart(style_figure(forecast_chart), width="stretch")
    st.subheader("Forecast line items")
    st.dataframe(forecast, width="stretch", hide_index=True)
    st.caption(
        "Historical operating free cash flow is not directly interchangeable with forecast "
        "FCFF: the historical issuer measure includes lease repayments."
    )
    download_frame(forecast, "Download forecast CSV", "lvmh_forecast.csv", "download_forecast")

with valuation_tab:
    st.subheader("Interactive discounted cash flow")
    left, right = st.columns([1, 2])
    with left:
        wacc_percent = st.slider(
            "WACC",
            min_value=5.0,
            max_value=15.0,
            value=float(base_wacc * 100),
            step=0.25,
            format="%.2f%%",
        )
        terminal_growth_percent = st.slider(
            "Terminal growth",
            min_value=0.0,
            max_value=4.5,
            value=float(base_growth * 100),
            step=0.25,
            format="%.2f%%",
        )
    wacc = wacc_percent / 100
    terminal_growth = terminal_growth_percent / 100
    current = calculate_dcf(fcff, wacc, terminal_growth, claims, shares)
    with right:
        cards = st.columns(4)
        cards[0].metric("Enterprise value", format_eur_m(current.enterprise_value))
        cards[1].metric("Equity value", format_eur_m(current.equity_value))
        cards[2].metric("Value per share", f"EUR {current.value_per_share:,.2f}")
        cards[3].metric(
            "PV of terminal value",
            format_percent(current.pv_terminal_value / current.enterprise_value),
        )
    st.caption(
        "The equity bridge deducts net debt, minority interests, "
        "minority purchase commitments, and lease liabilities. WACC and long-run growth "
        "are illustrative assumptions. Valuation date: 31 December 2025. The 2025 diluted "
        "weighted-average share count is a proxy, not a point-in-time count. Source: "
        "LVMH 2025 Financial Documents, pp. 18, 22, 24."
    )

    wacc_grid = np.linspace(max(terminal_growth + 0.005, wacc - 0.015), wacc + 0.015, 7)
    growth_grid = np.linspace(max(0.0, terminal_growth - 0.01), min(0.045, terminal_growth + 0.01), 7)
    sensitivity_rows = build_sensitivity_table(
        fcff, wacc_grid, growth_grid, claims, shares
    )
    sensitivity_frame = pd.DataFrame(sensitivity_rows)
    z_values = sensitivity_frame["value_per_share_eur"].to_numpy().reshape(
        len(wacc_grid), len(growth_grid)
    )
    heatmap = go.Figure(
        data=go.Heatmap(
            z=z_values,
            x=[f"{value:.2%}" for value in growth_grid],
            y=[f"{value:.2%}" for value in wacc_grid],
            colorscale=[[0, "#F3E9D7"], [0.5, CHAMPAGNE], [1, NAVY]],
            colorbar={"title": "EUR/share"},
            hovertemplate="WACC %{y}<br>Terminal growth %{x}<br>EUR %{z:,.2f}<extra></extra>",
        )
    )
    heatmap.update_layout(
        title="Value-per-share sensitivity around selected assumptions",
        xaxis_title="Terminal growth",
        yaxis_title="WACC",
    )
    st.plotly_chart(style_figure(heatmap, height=440), width="stretch")
    download_frame(
        pd.DataFrame(sensitivity_rows),
        "Download sensitivity grid",
        "lvmh_dcf_sensitivity.csv",
        "download_sensitivity",
    )
    with st.expander("Valuation assumptions and limitations"):
        st.write(
            {
                "Model WACC": f"{base_wacc:.2%}",
                "Risk-free rate": f"{assumption(data, 'risk_free_rate'):.2%}",
                "Equity risk premium": f"{assumption(data, 'equity_risk_premium'):.2%}",
                "Levered beta": assumption(data, "beta"),
                "Pre-tax cost of debt": f"{assumption(data, 'pre_tax_cost_of_debt'):.2%}",
                "Illustrative equity value (EUR m)": assumption(data, "equity_value_eur_m"),
                "Terminal growth": f"{base_growth:.2%}",
                "Diluted weighted-average shares (m)": shares,
            }
        )
        st.warning(
            "Market-derived inputs remain illustrative and have no reliable dated source. "
            "Lease liabilities are included in WACC weights and deducted once in the "
            "equity bridge; lease principal is excluded from FCFF. Forecast lease "
            "additions are zero and annual principal is held at the FY2025 reported amount."
        )

with risk_tab:
    st.subheader("Model bear, base, and bull cases")
    scenario_cards = st.columns(3)
    for card, scenario_name in zip(scenario_cards, ("Bear", "Base", "Bull")):
        row = scenarios.loc[scenarios["scenario"] == scenario_name].iloc[0]
        card.metric(f"{scenario_name} value/share", f"EUR {row.value_per_share_eur:,.2f}")
        card.caption(
            f"WACC {row.wacc:.1%} | terminal growth {row.terminal_growth:.1%}"
        )
    scenario_chart = px.bar(
        scenarios,
        x="scenario",
        y="value_per_share_eur",
        color="scenario",
        color_discrete_map={"Bear": BLUE, "Base": NAVY, "Bull": CHAMPAGNE},
    )
    scenario_chart.update_layout(title="Illustrative scenario value per share")
    st.plotly_chart(style_figure(scenario_chart), width="stretch")
    st.dataframe(scenarios, width="stretch", hide_index=True)
    st.caption(
        "Illustrative scenarios as of 31 December 2025. Forecast assumptions are from "
        "the workbook and are not LVMH guidance. Reported base-period financials were "
        "checked against LVMH's 2025 Financial Documents."
    )

    st.subheader("Monte Carlo valuation range")
    st.caption(
        "10,000 draws per structure, seed 42. Persistent shocks apply one growth and "
        "margin adjustment across all forecast years. Annual independent shocks redraw "
        "both by year. Independent triangular inputs: growth adjustment -2% to +2% "
        "(mode 0%), margin adjustment -3% to +2% (mode 0%), WACC base ±1% (mode base), "
        "and terminal growth 1.5% to 3.0% (mode 2.5%). These are assumption sensitivities, "
        "not empirically calibrated probabilities. Valuation date: 31 December 2025."
    )
    distribution = px.histogram(
        simulations,
        x="value_per_share_eur",
        nbins=50,
        color="shock_structure",
        barmode="overlay",
        opacity=0.55,
        color_discrete_map={"persistent": NAVY, "annual_independent": CHAMPAGNE},
    )
    for structure, color in (("persistent", NAVY), ("annual_independent", CHAMPAGNE)):
        median = simulations.loc[
            simulations["shock_structure"] == structure, "value_per_share_eur"
        ].median()
        distribution.add_vline(x=float(median), line_color=color, line_width=2)
    distribution.update_layout(
        title="Simulated DCF value per share by shock structure",
        xaxis_title="EUR/share",
    )
    st.plotly_chart(style_figure(distribution), width="stretch")
    summary = simulations.groupby("shock_structure")["value_per_share_eur"].agg(
        iterations="count",
        p05=lambda values: values.quantile(0.05),
        median="median",
        p95=lambda values: values.quantile(0.95),
    ).reset_index()
    summary = summary.rename(
        columns={
            "shock_structure": "Operating shock structure",
            "p05": "5th percentile EUR/share",
            "median": "Median EUR/share",
            "p95": "95th percentile EUR/share",
        }
    )
    st.dataframe(summary, width="stretch", hide_index=True)

with downloads:
    st.subheader("Download analysis")
    st.caption(
        "Download local CSV extracts, the verified cash-flow bridge, the research report, "
        "or the generated project database. The source Excel workbook is not required."
    )
    left, right = st.columns(2)
    with left:
        download_frame(historical, "Historical financials CSV", "lvmh_historical_financials.csv", "dl_hist")
        download_frame(segments, "Segment revenue CSV", "lvmh_segment_revenue.csv", "dl_segment_all")
        download_frame(forecast, "Forecast CSV", "lvmh_financial_forecast.csv", "dl_forecast")
        download_frame(
            data["financial_ratios"],
            "Financial ratios CSV",
            "lvmh_financial_ratios.csv",
            "dl_ratios",
        )
    with right:
        download_frame(
            fcf_reconciliation,
            "Official FCF reconciliation CSV",
            "lvmh_official_fcf_reconciliation.csv",
            "dl_fcf",
        )
        download_frame(scenarios, "Scenario analysis CSV", "lvmh_scenarios.csv", "dl_scenarios")
        download_frame(
            simulations,
            "Monte Carlo results CSV",
            "lvmh_monte_carlo_results.csv",
            "dl_monte_carlo",
        )
        source_checks_path = ROOT / "outputs" / "official_source_verification.csv"
        if source_checks_path.exists():
            st.download_button(
                "Official-source verification CSV",
                data=source_checks_path.read_bytes(),
                file_name="lvmh_official_source_verification.csv",
                mime="text/csv",
                key="dl_source_checks",
            )
        report_path = ROOT / "reports" / "equity_research_report.md"
        if report_path.exists():
            st.download_button(
                "Equity research report (Markdown)",
                data=report_path.read_bytes(),
                file_name="lvmh_equity_research_report.md",
                mime="text/markdown",
                key="dl_report",
            )
        database_path = ROOT / "data" / "lvmh_financials.sqlite"
        st.download_button(
            "SQLite analysis database",
            data=database_path.read_bytes(),
            file_name="lvmh_financials.sqlite",
            mime="application/vnd.sqlite3",
            key="dl_database",
        )

st.divider()
st.markdown(
    '<p class="source-line">Sources: LVMH 2025 Financial Documents and generated project datasets. '
    'Forecasts and valuation assumptions are illustrative, not company guidance or investment advice.</p>',
    unsafe_allow_html=True,
)
