import sqlite3
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
DATABASE = ROOT / "data" / "lvmh_financials.sqlite"
SQL_TEXT = (ROOT / "sql" / "queries.sql").read_text(encoding="utf-8")
QUERIES = [part.strip() for part in SQL_TEXT.split(";") if part.strip()]


@pytest.fixture
def database():
    assert DATABASE.is_file(), "Run the project pipeline before SQL tests."
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
    finally:
        connection.close()


def test_historical_growth_matches_independently_calculated_official_revenue(database):
    rows = database.execute(QUERIES[3]).fetchall()
    growth = {row["year"]: row["yoy_growth"] for row in rows}
    assert growth[2023] is None
    assert growth[2024] == pytest.approx(84_683 / 86_153 - 1, abs=1e-12)
    assert growth[2025] == pytest.approx(80_807 / 84_683 - 1, abs=1e-12)


def test_historical_growth_nulls_zero_and_missing_prior_periods():
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE historical_financials (year INTEGER, revenue_eur_m INTEGER)")
    connection.executemany(
        "INSERT INTO historical_financials VALUES (?, ?)",
        [(2020, 0), (2021, 100), (2023, 150), (2024, None)],
    )
    rows = connection.execute(QUERIES[3]).fetchall()
    assert rows[0][2] is None
    assert rows[1][2] is None  # prior denominator is zero
    assert rows[2][2] is None  # 2022 is missing
    assert rows[3][2] is None  # missing current and prior values
    connection.close()


def test_segment_growth_uses_float_division_and_requires_consecutive_years(database):
    rows = database.execute(QUERIES[2]).fetchall()
    row = next(row for row in rows if row["year"] == 2025 and row["segment"] == "Fashion & Leather Goods")
    assert row["yoy_growth"] == pytest.approx(37_770 / 41_060 - 1, abs=1e-12)
    assert isinstance(row["yoy_growth"], float)


def test_segment_growth_nulls_zero_denominator_and_missing_years():
    connection = sqlite3.connect(":memory:")
    connection.execute("CREATE TABLE segment_revenue (year INTEGER, segment TEXT, revenue_eur_m INTEGER)")
    connection.executemany(
        "INSERT INTO segment_revenue VALUES (?, ?, ?)",
        [(2020, "A", 0), (2021, "A", 5), (2023, "A", 7)],
    )
    rows = connection.execute(QUERIES[2]).fetchall()
    assert [row[3] for row in rows] == [None, None, None]
    connection.close()


def test_revenue_union_and_segment_aggregation_reconcile(database):
    revenue_rows = database.execute(QUERIES[0]).fetchall()
    totals = {row[0]: row[1] for row in database.execute(QUERIES[1]).fetchall()}
    for row in revenue_rows:
        if row[1] == "reported_actual":
            assert totals[row[0]] == pytest.approx(row[2], abs=1e-6)


def test_ratio_query_preserves_null_ratios_and_missing_revenue(database):
    rows = database.execute(QUERIES[4]).fetchall()
    assert rows
    assert all(row[4] is None for row in rows if row[2] is None)


def test_reported_financial_ratios_match_independent_arithmetic(database):
    values = {
        row[0]: row[1]
        for row in database.execute(
            "SELECT ratio, value FROM financial_ratios WHERE year = 2025"
        ).fetchall()
    }
    assert values["revenue_yoy_growth"] == pytest.approx(80_807 / 84_683 - 1, abs=1e-12)
    assert values["recurring_operating_margin"] == pytest.approx(17_755 / 80_807, abs=1e-12)
    assert values["net_profit_margin"] == pytest.approx(11_222 / 80_807, abs=1e-12)
    assert values["net_profit_group_share_margin"] == pytest.approx(10_878 / 80_807, abs=1e-12)


def test_monte_carlo_sql_groups_each_shock_structure(database):
    rows = database.execute(QUERIES[5]).fetchall()
    counts = {row[0]: row[1] for row in rows}
    assert counts == {"annual_independent": 10_000, "persistent": 10_000}


def test_fcf_bridge_sql_matches_official_reported_figures(database):
    rows = database.execute(QUERIES[6]).fetchall()
    assert [row[0] for row in rows] == [2023, 2024, 2025]
    assert [row[5] for row in rows] == [8_104, 10_478, 11_333]
    assert all(row[6] == 0 for row in rows)


def test_forecast_sql_has_reconciled_cash_and_lease_inputs(database):
    rows = database.execute(QUERIES[7]).fetchall()
    assert len(rows) == 5
    assert all(row[1] is not None and row[5] is not None for row in rows)
    assert all(row[4] <= 0 and row[5] >= 0 for row in rows)
