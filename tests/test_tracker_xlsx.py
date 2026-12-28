import importlib.util
from pathlib import Path

import pytest

openpyxl = pytest.importorskip("openpyxl")
ROOT = Path(__file__).resolve().parents[1]


def test_workbook_matches_tracker_md():
    spec = importlib.util.spec_from_file_location("build_tracker_xlsx", ROOT / "scripts" / "build_tracker_xlsx.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    wanted = mod.rows((ROOT / "TRACKER.md").read_text())
    wb = openpyxl.load_workbook(ROOT / "TRACKER.xlsx", read_only=True)
    for sheet, rows in zip(wb.worksheets, wanted):
        held = [tuple(r[:len(rows[0])]) for r in sheet.iter_rows(min_row=2, values_only=True)]
        assert held == [tuple(r) for r in rows], f"{sheet.title}: run scripts/build_tracker_xlsx.py"
