import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "lvmh_financials.sqlite"
REQUIRED_TABLES = {
    "historical_financials",
    "segment_revenue",
    "financial_forecasts",
    "financial_ratios",
    "valuation_assumptions",
    "scenario_results",
    "monte_carlo_results",
    "official_fcf_reconciliation",
}


def test_generated_dataset_database_is_sufficient_for_dashboard():
    assert DATABASE.is_file()
    with sqlite3.connect(DATABASE) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        assert REQUIRED_TABLES <= tables
        assert connection.execute(
            "SELECT COUNT(*) FROM historical_financials"
        ).fetchone()[0] > 0
        assert connection.execute(
            "SELECT COUNT(*) FROM financial_forecasts"
        ).fetchone()[0] == 5
        counts = dict(
            connection.execute(
                "SELECT shock_structure, COUNT(*) FROM monte_carlo_results GROUP BY shock_structure"
            ).fetchall()
        )
        assert counts == {"persistent": 10_000, "annual_independent": 10_000}
        assert connection.execute(
            "SELECT COUNT(*) FROM financial_forecasts WHERE data_status != 'illustrative_forecast'"
        ).fetchone()[0] == 0
        assert connection.execute(
            "SELECT COUNT(*) FROM financial_forecasts WHERE cash_eur_m IS NULL OR lease_liabilities_eur_m IS NULL"
        ).fetchone()[0] == 0
