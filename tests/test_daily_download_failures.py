"""B-318, B-319: a download that fails or is not a CSV is reported, not lost in a traceback or passed as success."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backfill_bhav500 as bhav
import backfill_delivery as delivery


def test_a_web_page_instead_of_the_file_is_a_failed_date(monkeypatch):
    monkeypatch.setattr(bhav, "fetch_bhavcopy_csv", lambda d: "<html><body>Access denied</body></html>")
    monkeypatch.setattr(bhav.time, "sleep", lambda s: None)
    assert bhav.fetch(pd.Timestamp("2026-12-24"))[2] == "failed"


