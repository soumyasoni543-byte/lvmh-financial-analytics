import numpy as np
import pytest

from models.dcf import (
    build_forecast_fcff,
    build_sensitivity_table,
    calculate_dcf,
    calculate_wacc,
    run_monte_carlo,
)


def test_wacc_uses_market_value_weights():
    actual = calculate_wacc(0.03, 0.05, 1.1, 0.035, 0.28, 250_000, 20_343)
    assert actual == pytest.approx(0.08050011873804759, abs=1e-12)


def test_wacc_includes_lease_debt_at_the_stated_cost():
    actual = calculate_wacc(
        0.03, 0.05, 1.1, 0.035, 0.28, 250_000, 20_343,
        lease_debt=16_018, lease_cost_of_debt=0.035,
    )
    assert actual == pytest.approx(0.07740682984065568, abs=1e-12)


def test_dcf_reconciles_to_workbook_case():
    result = calculate_dcf(
        [13259.772535485688, 13782.91964817201, 15023.14886689075,
         16580.84459011261, 17171.131322590172],
        0.07740682984065568,
        0.025,
        30_683,
        497.976118,
    )
    assert result.enterprise_value == pytest.approx(291658.04649225745, abs=1e-6)
    assert result.equity_value == pytest.approx(260975.04649225745, abs=1e-6)
    assert result.value_per_share == pytest.approx(524.0714103728513, abs=1e-6)
    assert result.equity_value == pytest.approx(result.enterprise_value - 30_683)


def test_lease_claim_is_deducted_once_in_enterprise_to_equity_bridge():
    result = calculate_dcf([100.0], 0.10, 0.02, 20.0, 1.0)
    assert result.equity_value == pytest.approx(result.enterprise_value - 20.0)


def test_dcf_rejects_terminal_growth_at_or_above_wacc():
    with pytest.raises(ValueError, match="WACC must exceed terminal growth"):
        calculate_dcf([100.0], 0.08, 0.08, 0.0, 100.0)


@pytest.mark.parametrize(
    "wacc,growth,claims,shares",
    [(float("nan"), 0.02, 0.0, 1.0), (0.08, 0.02, float("inf"), 1.0), (0.08, 0.02, 0.0, 0.0)],
)
def test_dcf_rejects_nonfinite_or_invalid_scalar_inputs(wacc, growth, claims, shares):
    with pytest.raises(ValueError):
        calculate_dcf([100.0], wacc, growth, claims, shares)


def test_sensitivity_grid_reconciles_and_has_expected_direction():
    fcff = [100.0, 110.0]
    rows = build_sensitivity_table(fcff, [0.08, 0.09], [0.01, 0.02], 20.0, 10.0)
    grid = {(row["wacc"], row["terminal_growth"]): row["value_per_share_eur"] for row in rows}
    base = calculate_dcf(fcff, 0.08, 0.01, 20.0, 10.0)
    assert grid[(0.08, 0.01)] == pytest.approx(base.value_per_share)
    assert grid[(0.08, 0.02)] > grid[(0.08, 0.01)]
    assert grid[(0.09, 0.01)] < grid[(0.08, 0.01)]


def test_forecast_fcff_uses_historical_working_capital_base():
    revenue, fcff = build_forecast_fcff(
        80_807,
        18_768,
        np.array([-0.0012515004888189463]),
        0,
        np.array([0.22]),
        0,
        np.array([0.008]),
        0.28,
        np.array([0.07]),
        np.array([0.06]),
        np.array([0.2308906422954651]),
    )
    assert revenue[0] == pytest.approx(80_705.87, abs=1e-6)
    assert fcff[0] == pytest.approx(13_259.772535485688, abs=1e-6)


def test_monte_carlo_persistent_and_annual_shocks_are_seeded_and_bounded():
    kwargs = dict(
        starting_revenue=80_807,
        starting_working_capital=18_768,
        base_growth=np.zeros(5),
        recurring_margins=np.full(5, 0.22),
        other_operating_expense_rates=np.full(5, 0.008),
        tax_rate=0.28,
        da_rates=np.full(5, 0.07),
        capex_rates=np.full(5, 0.06),
        working_capital_revenue_ratios=np.full(5, 0.23),
        claims=30_683,
        diluted_shares_m=497.976118,
        base_wacc=0.0805,
        base_terminal_growth=0.025,
        iterations=25,
        seed=7,
    )
    persistent = run_monte_carlo(**kwargs, shock_structure="persistent")
    persistent_again = run_monte_carlo(**kwargs, shock_structure="persistent")
    annual = run_monte_carlo(**kwargs, shock_structure="annual_independent")
    assert persistent == persistent_again
    assert len(persistent) == len(annual) == 25
    assert all(0.0705 <= row["wacc"] <= 0.0905 for row in persistent + annual)
    assert all(0.015 <= row["terminal_growth"] <= 0.03 for row in persistent + annual)
    assert all(
        row["revenue_growth_adjustment_2026"] == row["revenue_growth_adjustment_2027"]
        for row in persistent
    )
    assert any(
        row["revenue_growth_adjustment_2026"] != row["revenue_growth_adjustment_2027"]
        for row in annual
    )
