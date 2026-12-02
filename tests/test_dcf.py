import numpy as np
import pytest

from models.dcf import calculate_dcf, calculate_wacc, build_forecast_fcff, run_monte_carlo


def test_wacc_uses_market_value_weights():
    actual = calculate_wacc(0.03, 0.05, 1.1, 0.035, 0.28, 250_000, 20_343)
    assert actual == pytest.approx(0.08050011873804759, abs=1e-12)


def test_dcf_reconciles_to_workbook_case():
    result = calculate_dcf(
        [13259.772535485688, 13782.91964817201, 15023.14886689075,
         16580.84459011261, 17171.131322590172],
        0.08050011873804759,
        0.025,
        30_683,
        497.976118,
    )
    assert result.enterprise_value == pytest.approx(275141.23063227034, abs=1e-6)
    assert result.equity_value == pytest.approx(244458.23063227034, abs=1e-6)
    assert result.value_per_share == pytest.approx(490.9035228718947, abs=1e-6)


def test_dcf_rejects_terminal_growth_at_or_above_wacc():
    with pytest.raises(ValueError, match="WACC must exceed terminal growth"):
        calculate_dcf([100.0], 0.08, 0.08, 0.0, 100.0)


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


def test_monte_carlo_is_seeded_and_bounded():
    kwargs = dict(
        starting_revenue=80_807,
        starting_working_capital=18_768,
        base_growth=np.array([0.0]),
        recurring_margins=np.array([0.22]),
        other_operating_expense_rates=np.array([0.008]),
        tax_rate=0.28,
        da_rates=np.array([0.07]),
        capex_rates=np.array([0.06]),
        working_capital_revenue_ratios=np.array([0.23]),
        claims=30_683,
        diluted_shares_m=497.976118,
        base_wacc=0.0805,
        base_terminal_growth=0.025,
        iterations=25,
        seed=7,
    )
    first = run_monte_carlo(**kwargs)
    second = run_monte_carlo(**kwargs)
    assert first == second
    assert len(first) == 25
    assert all(0.0705 <= row["wacc"] <= 0.0905 for row in first)
    assert all(0.015 <= row["terminal_growth"] <= 0.03 for row in first)
