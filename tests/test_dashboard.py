import shutil
from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_streamlit_dashboard_runs_from_generated_data_without_workbook(tmp_path):
    source_root = Path(__file__).resolve().parents[1]
    dashboard_dir = tmp_path / "dashboard"
    dashboard_dir.mkdir()
    shutil.copy2(source_root / "dashboard" / "app.py", dashboard_dir / "app.py")
    shutil.copytree(source_root / "models", tmp_path / "models")
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    shutil.copy2(
        source_root / "data" / "lvmh_financials.sqlite",
        data_dir / "lvmh_financials.sqlite",
    )

    assert not (tmp_path / "LVMH_Reviewed_Financial_Model.xlsx").exists()
    app = AppTest.from_file(str(dashboard_dir / "app.py")).run(timeout=30)
    assert not app.exception
    assert len(app.tabs) == 7
    assert len(app.metric) >= 5
    assert len(app.slider) >= 2
    app.slider[0].set_value(app.slider[0].value + 0.25).run(timeout=30)
    assert not app.exception
