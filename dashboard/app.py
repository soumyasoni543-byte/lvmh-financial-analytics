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
    [data-testid="stHeader"] {{
        position: sticky; top: 0; z-index: 1001; height: 2.75rem;
        background: rgba(247,248,250,0.97); border-bottom: 1px solid #E1E6EC;
    }}
    [data-testid="stMainBlockContainer"] {{
        max-width: 100%; padding-top: 1rem; padding-left: clamp(0.8rem, 2vw, 2rem);
        padding-right: clamp(0.8rem, 2vw, 2rem); padding-bottom: 1.25rem;
    }}
    [data-testid="stSidebar"] {{ background: {NAVY}; }}
    [data-testid="stSidebar"] * {{ color: #F7F8FA; }}
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {{ color: #D7DEE8; }}
    h1, h2, h3 {{ color: {NAVY}; letter-spacing: -0.02em; }}
    h1 {{ font-size: 2rem; line-height: 1.16; }}
    h1, h2, h3, [data-testid="stSubheader"] {{ overflow-wrap: anywhere; }}
    .hero {{
        background: linear-gradient(110deg, {NAVY}, #203B5A);
        border: 1px solid #2B4562; border-radius: 12px; color: white;
        padding: 1.05rem 1.35rem; margin: 0.15rem 0 0.8rem 0;
    }}
    .hero-kicker {{
        color: {CHAMPAGNE}; font-size: 0.72rem; font-weight: 700;
        letter-spacing: 0.16em; text-transform: uppercase;
    }}
    .hero-title {{ color: white; font-size: clamp(1.35rem, 2.6vw, 1.8rem); font-weight: 650; margin: 0.25rem 0; line-height: 1.18; }}
    .hero-copy {{ color: #D7DEE8; font-size: 0.9rem; margin: 0; }}
    div[data-testid="stMetric"] {{
        background: {WHITE}; border: 1px solid #E1E6EC; border-top: 3px solid {CHAMPAGNE};
        border-radius: 9px; padding: 0.72rem 0.82rem; min-width: 0; height: 100%;
        box-sizing: border-box; box-shadow: 0 2px 8px rgba(19,38,63,0.04);
    }}
    div[data-testid="stMetricLabel"] {{ min-height: 2.05rem; align-items: flex-start; }}
    div[data-testid="stMetricLabel"] p {{ color: {MUTED}; font-size: 0.76rem; line-height: 1.2; white-space: normal; }}
    div[data-testid="stMetricValue"] {{
        color: {NAVY}; font-weight: 650; font-size: clamp(0.98rem, 1.5vw, 1.42rem);
        line-height: 1.12; white-space: normal; overflow-wrap: anywhere;
    }}
    div[data-testid="stMetricValue"] > div {{ white-space: normal; overflow-wrap: anywhere; }}
    div[data-testid="stMetricDelta"] {{ font-size: 0.76rem; line-height: 1.18; white-space: normal; }}
    div[data-testid="stTabs"] [data-baseweb="tab-list"] {{ gap: 0.15rem; }}
    button[data-baseweb="tab"] {{ color: {MUTED}; font-weight: 600; white-space: nowrap; padding: 0.55rem 0.65rem; }}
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
        color: {INK}; padding: 0.58rem 0.78rem; font-size: 0.85rem; line-height: 1.45;
    }}
    .source-line {{ color: {MUTED}; font-size: 0.78rem; }}
    @media (max-width: 1100px) {{
        [data-testid="stMainBlockContainer"] {{ padding-top: 3.25rem; }}
        div[data-testid="stMetric"] {{ padding: 0.62rem 0.65rem; }}
        div[data-testid="stMetricLabel"] p {{ font-size: 0.72rem; }}
        div[data-testid="stMetricValue"] {{ font-size: clamp(0.92rem, 1.8vw, 1.18rem); }}
        button[data-baseweb="tab"] {{ padding: 0.5rem 0.45rem; font-size: 0.88rem; }}
    }}
    @media (max-width: 700px) {{
        /* Streamlit's mobile toolbar overlays the page top; reserve a clear row below it. */
        [data-testid="stMainBlockContainer"] {{ padding-top: 3.25rem; }}
        .hero {{ padding: 0.85rem 1rem; margin-bottom: 0.65rem; }}
        .hero-kicker {{ font-size: 0.64rem; letter-spacing: 0.12em; }}
        .hero-copy {{ font-size: 0.82rem; }}
        div[data-testid="stMetric"] {{ padding: 0.65rem 0.7rem; }}
        div[data-testid="stMetricValue"] {{ font-size: 1.12rem; }}
        div[data-testid="stMetricLabel"] {{ min-height: auto; }}
        div[data-testid="stMetricLabel"] p {{ font-size: 0.78rem; }}
        div[data-testid="stTabs"] [data-baseweb="tab-list"] {{ overflow-x: auto; }}
        button[data-baseweb="tab"] {{ padding: 0.48rem 0.55rem; font-size: 0.82rem; }}
        [data-testid="stDownloadButton"] button {{ width: 100%; white-space: normal; line-height: 1.25; }}
    }}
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
    amount = float(value)
    sign = "-" if amount < 0 else ""
    absolute = abs(amount)
    if absolute >= 1_000:
        return f"{sign}€{absolute / 1_000:,.2f}bn"
    return f"{sign}€{absolute:,.0f}m"


def format_eur_per_share(value: float) -> str:
    return f"€{value:,.2f}"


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
        title_font={"color": NAVY, "size": 16},
        title_x=0,
        legend_title_text="",
        legend={"orientation": "h", "x": 0, "y": -0.18, "xanchor": "left", "yanchor": "top", "font": {"size": 10}},
        margin={"l": 42, "r": 14, "t": 44, "b": 52},
        hoverlabel={"bgcolor": WHITE, "font_color": NAVY},
    )
    figure.update_xaxes(showgrid=False, linecolor="#D9E0E7", automargin=True)
    figure.update_yaxes(gridcolor="#E9EDF1", zerolinecolor="#D9E0E7", automargin=True)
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
    debt_change = latest.net_financial_debt_eur_m - prior.net_financial_debt_eur_m
    kpis[3].metric(
        "Net financial debt",
        format_eur_m(latest.net_financial_debt_eur_m),
        f"{format_eur_m(debt_change)} vs 2024",
        delta_color="inverse",
    )
    kpis[4].metric("Illustrative DCF/share", format_eur_per_share(base_valuation.value_per_share))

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
    comparison_long["EUR billion"] = comparison_long["EUR million"] / 1_000
    chart = px.line(
        comparison_long,
        x="year",
        y="EUR billion",
        color="measure",
        line_dash="data_status",
        markers=True,
        color_discrete_map={
            "Revenue": NAVY,
            "Recurring operating profit": BLUE,
            "Net profit": CHAMPAGNE,
        },
        hover_data={"data_status": True, "EUR billion": ":.2f"},
        labels={"EUR billion": "EUR billion", "data_status": "Data status"},
    )
    chart.update_layout(
        title="Reported results and illustrative outlook",
        yaxis_title="EUR billion",
        yaxis_tickprefix="€",
        yaxis_tickformat=".0f",
        hovermode="x unified",
    )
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
    performance_long["EUR billion"] = performance_long["EUR million"] / 1_000
    performance_chart = px.line(
        performance_long,
        x="year",
        y="EUR billion",
        color="measure",
        markers=True,
        color_discrete_map={
            "Revenue": NAVY,
            "Recurring operating profit": BLUE,
            "Net profit": CHAMPAGNE,
        },
    )
    performance_chart.update_layout(
        title="Reported revenue and profit",
        yaxis_title="EUR billion",
        yaxis_tickprefix="€",
        yaxis_tickformat=".0f",
        hovermode="x unified",
    )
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
    margin_chart.update_layout(
        title="Reported profitability margins",
        yaxis_title="Percent of revenue",
        yaxis_tickformat=".0%",
        hovermode="x unified",
    )
    st.plotly_chart(style_figure(margin_chart), width="stretch")

    st.subheader("Official operating free cash flow reconciliation")
    st.caption(
        "EUR millions. Lease-liability repayments explain the difference between cash "
        "flow after operating investment and LVMH's reported operating free cash flow."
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
    segment_chart_data = selected_segments.copy()
    segment_chart_data["revenue_eur_bn"] = segment_chart_data["revenue_eur_m"] / 1_000
    segment_chart = px.bar(
        segment_chart_data,
        x="year",
        y="revenue_eur_bn",
        color="segment",
        barmode="stack",
        hover_data={"revenue_eur_bn": ":.2f", "revenue_eur_m": ":,.0f", "data_status": True},
        labels={"revenue_eur_bn": "EUR billion", "revenue_eur_m": "EUR million", "data_status": "Data status"},
        color_discrete_sequence=[NAVY, BLUE, CHAMPAGNE, "#8190A1", "#B6A58A", GREEN],
    )
    segment_chart.update_layout(
        title="Revenue mix by business group",
        yaxis_title="EUR billion",
        yaxis_tickprefix="€",
        yaxis_tickformat=".0f",
        barmode="stack",
        hovermode="x unified",
    )
    st.plotly_chart(style_figure(segment_chart), width="stretch")
    growth = selected_segments.dropna(subset=["yoy_growth"])
    growth_chart = px.line(
        growth,
        x="year",
        y="yoy_growth",
        color="segment",
        markers=True,
        hover_data={"yoy_growth": ":.1%", "segment": True},
        color_discrete_sequence=[NAVY, BLUE, CHAMPAGNE, "#8190A1", "#B6A58A", GREEN],
    )
    growth_chart.update_layout(
        title="Business-group revenue growth",
        yaxis_title="Year-over-year change",
        yaxis_tickformat=".0%",
        hovermode="x unified",
    )
    st.plotly_chart(style_figure(growth_chart), width="stretch")
    st.dataframe(
        selected_segments.pivot(index="segment", columns="year", values="revenue_eur_m").round(1),
        width="stretch",
    )
    st.caption("Tabular revenue values are EUR millions; chart axes are EUR billions.")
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
    forecast_comparison["EUR billion"] = forecast_comparison["EUR million"] / 1_000
    forecast_chart = px.line(
        forecast_comparison,
        x="year",
        y="EUR billion",
        color="measure",
        line_dash="data_status",
        markers=True,
        color_discrete_map={
            "Revenue": NAVY,
            "Recurring operating profit": BLUE,
            "Net profit": CHAMPAGNE,
        },
        hover_data={"data_status": True, "measure": True, "EUR billion": ":.2f"},
    )
    forecast_chart.update_layout(
        title="Reported actuals and illustrative forecast",
        yaxis_title="EUR billion",
        yaxis_tickprefix="€",
        yaxis_tickformat=".0f",
        hovermode="x unified",
    )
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
        valuation_cards = st.columns(2)
        valuation_cards[0].metric("Enterprise value", format_eur_m(current.enterprise_value))
        valuation_cards[1].metric("Equity value", format_eur_m(current.equity_value))
        share_cards = st.columns(2)
        share_cards[0].metric("Value per share", format_eur_per_share(current.value_per_share))
        share_cards[1].metric(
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
    growth_labels = [f"{value:.2%}" for value in growth_grid]
    wacc_labels = [f"{value:.2%}" for value in wacc_grid]
    heatmap = go.Figure(
        data=go.Heatmap(
            z=z_values,
            x=growth_grid,
            y=wacc_grid,
            colorscale=[[0, "#F3E9D7"], [0.5, CHAMPAGNE], [1, NAVY]],
            zmin=float(np.nanmin(z_values)),
            zmax=float(np.nanmax(z_values)),
            colorbar={"title": "EUR/share"},
            hovertemplate="WACC %{y:.2%}<br>Terminal growth %{x:.2%}<br>Value: €%{z:,.2f}/share<extra></extra>",
        )
    )
    z_min = float(np.nanmin(z_values))
    z_max = float(np.nanmax(z_values))
    z_span = max(z_max - z_min, 1e-9)
    for row_index, selected_wacc in enumerate(wacc_grid):
        for column_index, selected_growth in enumerate(growth_grid):
            value = float(z_values[row_index, column_index])
            normalized = (value - z_min) / z_span
            text_color = WHITE if normalized >= 0.76 else NAVY
            heatmap.add_annotation(
                x=float(selected_growth),
                y=float(selected_wacc),
                text=f"€{value:,.0f}",
                showarrow=False,
                font={"color": text_color, "size": 9},
                xanchor="center",
                yanchor="middle",
            )
    selected_row = int(np.argmin(np.abs(wacc_grid - wacc)))
    selected_column = int(np.argmin(np.abs(growth_grid - terminal_growth)))
    x_half = float(np.min(np.diff(growth_grid)) / 2) if len(growth_grid) > 1 else 0.005
    y_half = float(np.min(np.diff(wacc_grid)) / 2) if len(wacc_grid) > 1 else 0.005
    heatmap.add_shape(
        type="rect",
        x0=float(growth_grid[selected_column] - x_half),
        x1=float(growth_grid[selected_column] + x_half),
        y0=float(wacc_grid[selected_row] - y_half),
        y1=float(wacc_grid[selected_row] + y_half),
        line={"color": CHAMPAGNE, "width": 4},
        fillcolor="rgba(0,0,0,0)",
        layer="above",
    )
    heatmap.update_layout(
        title="DCF value per diluted share",
        xaxis_title="Terminal growth",
        yaxis_title="WACC",
        xaxis={"tickmode": "array", "tickvals": growth_grid, "ticktext": growth_labels, "range": [growth_grid.min() - x_half, growth_grid.max() + x_half]},
        yaxis={"tickmode": "array", "tickvals": wacc_grid, "ticktext": wacc_labels, "range": [wacc_grid.min() - y_half, wacc_grid.max() + y_half]},
        margin={"l": 62, "r": 20, "t": 48, "b": 42},
    )
    st.plotly_chart(style_figure(heatmap, height=410), width="stretch")
    st.caption(
        f"Gold outline marks the selected WACC ({wacc:.2%}) and terminal growth "
        f"({terminal_growth:.2%}); the value is also printed inside each cell."
    )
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
        card.metric(f"{scenario_name} value/share", format_eur_per_share(row.value_per_share_eur))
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
    scenario_chart.update_layout(
        title="Illustrative scenario value per share",
        yaxis_title="EUR per diluted share",
        yaxis_tickprefix="€",
        yaxis_tickformat=".0f",
    )
    scenario_chart.update_traces(
        hovertemplate="%{x}<br>Value: €%{y:,.2f}/share<extra></extra>"
    )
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
        xaxis_title="EUR per diluted share",
        xaxis_tickprefix="€",
        xaxis_tickformat=".0f",
        yaxis_title="Simulation count",
    )
    distribution.update_traces(
        hovertemplate="Value: €%{x:,.2f}/share<br>Simulations: %{y}<extra>%{fullData.name}</extra>"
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
    st.subheader("Research and development disclosure")
    disclosure_left, disclosure_right = st.columns(2)
    with disclosure_left:
        st.markdown("**Independent research**")
        st.caption(
            "An independent educational research case study. It is not affiliated with, "
            "commissioned by, or endorsed by LVMH, and it is not investment advice."
        )
    with disclosure_right:
        st.markdown("**AI-assisted development**")
        st.caption(
            "AI tools assisted with code review, test drafting, and documentation. "
            "Reported figures are checked against the cited company disclosures; "
            "AI was not used as a source for market inputs or financial facts."
        )

st.divider()
st.markdown(
    '<p class="source-line">Sources: LVMH 2025 Financial Documents and generated project datasets. '
    'Independent educational research; AI-assisted development is disclosed above. '
    'Forecasts and valuation assumptions are illustrative, not company guidance or investment advice.</p>',
    unsafe_allow_html=True,
)
