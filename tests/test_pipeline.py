import hashlib
import json
from pathlib import Path

import pandas as pd
import pytest

from src.build_project import ROOT, WORKBOOK, build

pytestmark = pytest.mark.skipif(
    not WORKBOOK.is_file(),
    reason="The private source workbook is not included in the public repository.",
)


def test_pipeline_audits_workbook_and_reconciles_dcf():
    original_hash = hashlib.sha256(WORKBOOK.read_bytes()).hexdigest()
    result = build()
    assert hashlib.sha256(WORKBOOK.read_bytes()).hexdigest() == original_hash
    assert result["workbook_audit"]["worksheet_count"] == 17
    assert result["workbook_audit"]["formula_count"] >= 817
    assert result["workbook_audit"]["cached_formula_errors"] == 0
    assert result["validation_passed"] == result["validation_total"]
    assert result["monte_carlo_count"] == 20_000
    assert result["value_per_share_eur"] == pytest.approx(524.071410, abs=1e-3)

    checks = pd.read_csv(ROOT / "outputs" / "model_validation.csv")
    assert checks["passed"].all()
    fcf = pd.read_csv(ROOT / "data" / "official_fcf_reconciliation.csv")
    assert fcf["year"].tolist() == [2023, 2024, 2025]
    assert fcf["difference_eur_m"].abs().max() == 0
    source_checks = pd.read_csv(ROOT / "outputs" / "official_source_verification.csv")
    assert not (source_checks["status"] == "mismatch").any()
    assert (source_checks["status"] == "verified").any()
    growth = source_checks[source_checks["metric"].str.contains("revenue growth", case=False)]
    assert not growth.empty
    assert (growth["status"] == "verified").all()
    validation_summary = pd.read_csv(ROOT / "outputs" / "validation_summary.csv")
    assert {"source_verification", "arithmetic_reconciliation"}.issubset(set(validation_summary["category"]))
    economic_review = pd.read_csv(ROOT / "outputs" / "economic_model_review.csv")
    assert not economic_review.empty
    mc = pd.read_csv(ROOT / "outputs" / "monte_carlo_summary.csv")
    assert set(mc["shock_structure"]) == {"persistent", "annual_independent"}
    audit = json.loads((ROOT / "outputs" / "workbook_audit.json").read_text(encoding="utf-8"))
    assert len(audit["per_sheet_formula_counts"]) == 17
    assert audit["official_source_verification"]["numeric_comparisons_failed"] == 0
    assert (ROOT / "reports" / "equity_research_report.md").exists()
