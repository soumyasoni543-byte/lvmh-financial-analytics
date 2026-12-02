"""Transparent DCF, WACC, scenario, and simulation calculations."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.stats import triang


@dataclass(frozen=True)
class Valuation:
    pv_forecast_fcff: float
    terminal_value: float
    pv_terminal_value: float
    enterprise_value: float
    equity_value: float
    value_per_share: float


def calculate_wacc(
    risk_free_rate: float,
    equity_risk_premium: float,
    beta: float,
    pre_tax_cost_of_debt: float,
    tax_rate: float,
    equity_value: float,
    gross_debt: float,
) -> float:
    """Calculate market-value-weighted WACC from the stated inputs."""
    if equity_value <= 0 or gross_debt < 0:
        raise ValueError("Equity value must be positive and gross debt non-negative.")
    cost_of_equity = risk_free_rate + beta * equity_risk_premium
    after_tax_cost_of_debt = pre_tax_cost_of_debt * (1 - tax_rate)
    total_capital = equity_value + gross_debt
    return (
        equity_value / total_capital * cost_of_equity
        + gross_debt / total_capital * after_tax_cost_of_debt
    )


def calculate_dcf(
    fcff: list[float] | np.ndarray,
    wacc: float,
    terminal_growth: float,
    net_debt_and_other_claims: float,
    diluted_shares_m: float,
) -> Valuation:
    """Value forecast FCFF using an end-year convention and Gordon growth."""
    cash_flows = np.asarray(fcff, dtype=float)
    if cash_flows.ndim != 1 or cash_flows.size == 0:
        raise ValueError("FCFF must contain at least one forecast year.")
    if not np.all(np.isfinite(cash_flows)):
        raise ValueError("FCFF contains non-finite values.")
    if diluted_shares_m <= 0:
        raise ValueError("Diluted shares must be positive.")
    if wacc <= terminal_growth:
        raise ValueError("WACC must exceed terminal growth.")
    if wacc <= -1:
        raise ValueError("WACC must be greater than -100%.")

    periods = np.arange(1, cash_flows.size + 1, dtype=float)
    pv_forecast = float(np.sum(cash_flows / (1 + wacc) ** periods))
    terminal_value = float(cash_flows[-1] * (1 + terminal_growth) / (wacc - terminal_growth))
    pv_terminal = terminal_value / (1 + wacc) ** cash_flows.size
    enterprise_value = pv_forecast + pv_terminal
    equity_value = enterprise_value - net_debt_and_other_claims
    return Valuation(
        pv_forecast_fcff=pv_forecast,
        terminal_value=terminal_value,
        pv_terminal_value=pv_terminal,
        enterprise_value=enterprise_value,
        equity_value=equity_value,
        value_per_share=equity_value / diluted_shares_m,
    )


def build_forecast_fcff(
    starting_revenue: float,
    starting_working_capital: float,
    base_growth: np.ndarray,
    growth_adjustment: float,
    recurring_margins: np.ndarray,
    margin_adjustment: float,
    other_operating_expense_rates: np.ndarray,
    tax_rate: float,
    da_rates: np.ndarray,
    capex_rates: np.ndarray,
    working_capital_revenue_ratios: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Forecast revenue and FCFF using the workbook's stated operating drivers."""
    count = len(base_growth)
    inputs = (
        recurring_margins,
        other_operating_expense_rates,
        da_rates,
        capex_rates,
        working_capital_revenue_ratios,
    )
    if any(len(values) != count for values in inputs):
        raise ValueError("Every forecast driver must have the same number of years.")
    if starting_revenue <= 0 or not 0 <= tax_rate < 1:
        raise ValueError("Revenue must be positive and tax rate must be in [0, 1).")

    revenue = np.empty(count, dtype=float)
    prior_revenue = starting_revenue
    for index, growth in enumerate(base_growth):
        revenue[index] = prior_revenue * (1 + growth + growth_adjustment)
        prior_revenue = revenue[index]

    working_capital = revenue * working_capital_revenue_ratios
    change_in_working_capital = np.diff(
        np.concatenate(([starting_working_capital], working_capital))
    )
    ebit = revenue * (
        recurring_margins + margin_adjustment - other_operating_expense_rates
    )
    fcff = (
        ebit * (1 - tax_rate)
        + revenue * da_rates
        - revenue * capex_rates
        - change_in_working_capital
    )
    return revenue, fcff


def run_monte_carlo(
    *,
    starting_revenue: float,
    starting_working_capital: float,
    base_growth: np.ndarray,
    recurring_margins: np.ndarray,
    other_operating_expense_rates: np.ndarray,
    tax_rate: float,
    da_rates: np.ndarray,
    capex_rates: np.ndarray,
    working_capital_revenue_ratios: np.ndarray,
    claims: float,
    diluted_shares_m: float,
    base_wacc: float,
    base_terminal_growth: float,
    iterations: int = 10_000,
    seed: int = 42,
) -> list[dict[str, float | int]]:
    """Sample bounded, illustrative assumption ranges anchored to workbook cases."""
    if iterations < 1:
        raise ValueError("Iterations must be positive.")
    rng = np.random.default_rng(seed)
    count = len(base_growth)
    revenue_adjustments = triang.rvs(
        0.5, loc=-0.02, scale=0.04, size=iterations, random_state=rng
    )
    margin_adjustments = triang.rvs(
        0.6, loc=-0.03, scale=0.05, size=iterations, random_state=rng
    )
    wacc_samples = triang.rvs(
        0.5, loc=base_wacc - 0.01, scale=0.02, size=iterations, random_state=rng
    )
    growth_samples = triang.rvs(
        (0.025 - 0.015) / (0.03 - 0.015),
        loc=0.015,
        scale=0.015,
        size=iterations,
        random_state=rng,
    )
    results: list[dict[str, float | int]] = []
    for trial in range(iterations):
        _, fcff = build_forecast_fcff(
            starting_revenue,
            starting_working_capital,
            base_growth,
            float(revenue_adjustments[trial]),
            recurring_margins,
            float(margin_adjustments[trial]),
            other_operating_expense_rates,
            tax_rate,
            da_rates,
            capex_rates,
            working_capital_revenue_ratios,
        )
        valuation = calculate_dcf(
            fcff,
            float(wacc_samples[trial]),
            float(growth_samples[trial]),
            claims,
            diluted_shares_m,
        )
        results.append(
            {
                "simulation_id": trial + 1,
                "revenue_growth_adjustment": float(revenue_adjustments[trial]),
                "operating_margin_adjustment": float(margin_adjustments[trial]),
                "wacc": float(wacc_samples[trial]),
                "terminal_growth": float(growth_samples[trial]),
                "equity_value_eur_m": valuation.equity_value,
                "value_per_share_eur": valuation.value_per_share,
            }
        )
    return results
