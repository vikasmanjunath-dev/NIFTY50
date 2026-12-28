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


def test_delivery_refresh_that_could_not_download_exits_nonzero(tmp_path, monkeypatch):
    def refuse(day):
        raise RuntimeError("refused")
    monkeypatch.setattr(delivery, "PATH", tmp_path / "d.parquet")
    monkeypatch.setattr(delivery, "fetch_bhavcopy_csv", refuse)
    monkeypatch.setattr(delivery, "pending_days", lambda *a: [pd.Timestamp("2026-12-24")])
    assert delivery.run(recent=True) == 1
    assert not delivery.PATH.exists()


def test_fii_dii_refresh_that_returned_nothing_exits_nonzero(tmp_path, monkeypatch):
    import backfill_fii_dii as flows

    monkeypatch.setattr(flows, "DATA_RAW_DIR", tmp_path)
    monkeypatch.setattr(flows, "ingest_fii_flow", lambda a, b: pd.DataFrame(columns=["event_time", "quality_flag"]))
    monkeypatch.setattr(flows, "ingest_dii_flow", lambda a, b: pd.DataFrame(columns=["event_time", "quality_flag"]))
    assert flows.run() == 1 and not list(tmp_path.iterdir())
