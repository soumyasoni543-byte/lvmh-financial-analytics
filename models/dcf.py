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
    lease_debt: float = 0.0,
    lease_cost_of_debt: float | None = None,
) -> float:
    """Calculate market-value-weighted WACC, including IFRS 16 lease debt."""
    inputs = np.asarray(
        [risk_free_rate, equity_risk_premium, beta, pre_tax_cost_of_debt,
         tax_rate, equity_value, gross_debt, lease_debt],
        dtype=float,
    )
    if not np.all(np.isfinite(inputs)):
        raise ValueError("WACC inputs must be finite.")
    if equity_value <= 0 or gross_debt < 0 or lease_debt < 0:
        raise ValueError("Equity value must be positive and debt balances non-negative.")
    if not 0 <= tax_rate < 1:
        raise ValueError("Tax rate must be in [0, 1).")
    if lease_cost_of_debt is None:
        lease_cost_of_debt = pre_tax_cost_of_debt
    if not np.isfinite(lease_cost_of_debt):
        raise ValueError("Lease cost of debt must be finite.")
    cost_of_equity = risk_free_rate + beta * equity_risk_premium
    after_tax_cost_of_debt = pre_tax_cost_of_debt * (1 - tax_rate)
    after_tax_lease_cost = lease_cost_of_debt * (1 - tax_rate)
    total_capital = equity_value + gross_debt + lease_debt
    return (
        equity_value / total_capital * cost_of_equity
        + gross_debt / total_capital * after_tax_cost_of_debt
        + lease_debt / total_capital * after_tax_lease_cost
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
    scalar_inputs = np.asarray(
        [wacc, terminal_growth, net_debt_and_other_claims, diluted_shares_m],
        dtype=float,
    )
    if not np.all(np.isfinite(scalar_inputs)):
        raise ValueError("Valuation inputs must be finite.")
    if diluted_shares_m <= 0:
        raise ValueError("Diluted shares must be positive.")
    if terminal_growth <= -1:
        raise ValueError("Terminal growth must be greater than -100%.")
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


def build_sensitivity_table(
    fcff: list[float] | np.ndarray,
    wacc_values: list[float] | np.ndarray,
    terminal_growth_values: list[float] | np.ndarray,
    net_debt_and_other_claims: float,
    diluted_shares_m: float,
) -> list[dict[str, float]]:
    """Calculate value per share across a WACC and terminal-growth grid."""
    wacc_grid = np.asarray(wacc_values, dtype=float)
    growth_grid = np.asarray(terminal_growth_values, dtype=float)
    if wacc_grid.ndim != 1 or growth_grid.ndim != 1:
        raise ValueError("Sensitivity inputs must be one-dimensional.")
    if wacc_grid.size == 0 or growth_grid.size == 0:
        raise ValueError("Sensitivity grids must contain at least one value each.")
    rows: list[dict[str, float]] = []
    for selected_wacc in wacc_grid:
        for selected_growth in growth_grid:
            result = calculate_dcf(
                fcff,
                float(selected_wacc),
                float(selected_growth),
                net_debt_and_other_claims,
                diluted_shares_m,
            )
            rows.append(
                {
                    "wacc": float(selected_wacc),
                    "terminal_growth": float(selected_growth),
                    "value_per_share_eur": result.value_per_share,
                }
            )
    return rows


def build_forecast_fcff(
    starting_revenue: float,
    starting_working_capital: float,
    base_growth: np.ndarray,
    growth_adjustment: float | np.ndarray,
    recurring_margins: np.ndarray,
    margin_adjustment: float | np.ndarray,
    other_operating_expense_rates: np.ndarray,
    tax_rate: float,
    da_rates: np.ndarray,
    capex_rates: np.ndarray,
    working_capital_revenue_ratios: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Forecast revenue and FCFF using the workbook's stated operating drivers."""
    base_growth = np.asarray(base_growth, dtype=float)
    count = len(base_growth)
    drivers = [
        np.asarray(values, dtype=float)
        for values in (
            recurring_margins,
            other_operating_expense_rates,
            da_rates,
            capex_rates,
            working_capital_revenue_ratios,
        )
    ]
    if any(values.shape != (count,) for values in drivers):
        raise ValueError("Every forecast driver must have the same number of years.")
    recurring_margins, other_operating_expense_rates, da_rates, capex_rates, working_capital_revenue_ratios = drivers
    growth_adjustments = np.broadcast_to(np.asarray(growth_adjustment, dtype=float), (count,))
    margin_adjustments = np.broadcast_to(np.asarray(margin_adjustment, dtype=float), (count,))
    numeric_inputs = np.concatenate(
        ([starting_revenue, starting_working_capital, tax_rate], base_growth,
         growth_adjustments, recurring_margins, margin_adjustments,
         other_operating_expense_rates, da_rates, capex_rates,
         working_capital_revenue_ratios)
    )
    if not np.all(np.isfinite(numeric_inputs)):
        raise ValueError("Forecast inputs must be finite.")
    if count == 0:
        raise ValueError("At least one forecast year is required.")
    if starting_revenue <= 0 or not 0 <= tax_rate < 1:
        raise ValueError("Revenue must be positive and tax rate must be in [0, 1).")
    if starting_working_capital < 0 or np.any(working_capital_revenue_ratios < 0):
        raise ValueError("Working capital and its revenue ratios must be non-negative.")
    if np.any(base_growth + growth_adjustments <= -1):
        raise ValueError("Forecast revenue growth must exceed -100%.")

    revenue = np.empty(count, dtype=float)
    prior_revenue = starting_revenue
    for index, growth in enumerate(base_growth):
        revenue[index] = prior_revenue * (1 + growth + growth_adjustments[index])
        prior_revenue = revenue[index]

    working_capital = revenue * working_capital_revenue_ratios
    change_in_working_capital = np.diff(
        np.concatenate(([starting_working_capital], working_capital))
    )
    ebit = revenue * (
        recurring_margins + margin_adjustments - other_operating_expense_rates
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
    shock_structure: str = "persistent",
) -> list[dict[str, float | int | str]]:
    """Sample independent triangular inputs with persistent or annual operating shocks.

    Persistent shocks have perfect within-factor correlation across forecast years.
    Annual shocks are independent by year. Growth, margin, WACC and terminal-growth
    draws are independent of one another in both structures.
    """
    if iterations < 1:
        raise ValueError("Iterations must be positive.")
    if shock_structure not in {"persistent", "annual_independent"}:
        raise ValueError("shock_structure must be 'persistent' or 'annual_independent'.")
    rng = np.random.default_rng(seed)
    count = len(base_growth)
    if count == 0:
        raise ValueError("At least one forecast year is required.")
    shock_size = iterations if shock_structure == "persistent" else (iterations, count)
    revenue_adjustments = triang.rvs(
        0.5, loc=-0.02, scale=0.04, size=shock_size, random_state=rng
    )
    margin_adjustments = triang.rvs(
        0.6, loc=-0.03, scale=0.05, size=shock_size, random_state=rng
    )
    wacc_samples = triang.rvs(
        0.5, loc=base_wacc - 0.01, scale=0.02, size=iterations, random_state=rng
    )
    if not 0.015 <= base_terminal_growth <= 0.03:
        raise ValueError("Base terminal growth must be within the simulation bounds (1.5%-3.0%).")
    growth_samples = triang.rvs(
        (base_terminal_growth - 0.015) / (0.03 - 0.015),
        loc=0.015,
        scale=0.015,
        size=iterations,
        random_state=rng,
    )
    results: list[dict[str, float | int | str]] = []
    for trial in range(iterations):
        trial_growth = (
            np.full(count, revenue_adjustments[trial], dtype=float)
            if shock_structure == "persistent"
            else np.asarray(revenue_adjustments[trial], dtype=float)
        )
        trial_margin = (
            np.full(count, margin_adjustments[trial], dtype=float)
            if shock_structure == "persistent"
            else np.asarray(margin_adjustments[trial], dtype=float)
        )
        _, fcff = build_forecast_fcff(
            starting_revenue,
            starting_working_capital,
            base_growth,
            trial_growth,
            recurring_margins,
            trial_margin,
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
                "shock_structure": shock_structure,
                "seed": seed,
                "revenue_growth_adjustment": float(np.mean(trial_growth)),
                "operating_margin_adjustment": float(np.mean(trial_margin)),
                "wacc": float(wacc_samples[trial]),
                "terminal_growth": float(growth_samples[trial]),
                "equity_value_eur_m": valuation.equity_value,
                "value_per_share_eur": valuation.value_per_share,
                **{
                    f"revenue_growth_adjustment_{2026 + year}": float(trial_growth[year])
                    for year in range(count)
                },
                **{
                    f"operating_margin_adjustment_{2026 + year}": float(trial_margin[year])
                    for year in range(count)
                },
            }
        )
    return results
