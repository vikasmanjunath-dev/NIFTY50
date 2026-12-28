import importlib.util
from pathlib import Path

import pytest

openpyxl = pytest.importorskip("openpyxl")
ROOT = Path(__file__).resolve().parents[1]


def test_workbook_matches_tracker_md():
    spec = importlib.util.spec_from_file_location("build_tracker_xlsx", ROOT / "scripts" / "build_tracker_xlsx.py")
    mod = importlib.util.module_from_spec(spec)
