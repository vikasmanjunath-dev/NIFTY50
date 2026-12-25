"""The quarterly restatement check stores what it found, and says what it could not check (T-313)."""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "oneoff"))
import verify_fundamentals as verify


def run(tmp_path, monkeypatch, argv):
    store = tmp_path / "f.parquet"
    pd.DataFrame({"instrument_id": ["NSE:A"]}).to_parquet(store)
    monkeypatch.setattr(verify, "PATH", store)
    monkeypatch.setattr(verify, "REPORT", tmp_path / "restated.json")
    monkeypatch.setattr(verify, "ingestible_instrument_ids", lambda: ["NSE:A", "NSE:B", "NSE:C"])

    def filings(iid, since):
        if iid == "NSE:B":
            raise OSError("offline")
        return pd.DataFrame({"to_date": [1, 1, 2]}) if iid == "NSE:A" else pd.DataFrame()

    monkeypatch.setattr(verify, "filings_since", filings)
    monkeypatch.setattr(verify, "check", lambda iid, stored, since, filings: (stored.iloc[0:0], []))
    monkeypatch.setattr(verify, "restated", lambda iid, filings: ["NSE:A restated"] if len(filings) else [])
    return verify.run(argv)


def test_report_is_stored_with_failures_named(tmp_path, monkeypatch):
    assert run(tmp_path, monkeypatch, ["--restated"]) == 1
    report = json.loads((tmp_path / "restated.json").read_text())
    assert report["checked"] == 2 and report["not_checked"] == ["NSE:B"] and report["no_filings_listed"] == ["NSE:C"]
    assert report["quarters_listed"] == 2 and report["quarters_with_a_later_filing"] == 1
    assert report["restated_later"] == ["NSE:A restated"]


def test_a_run_on_named_companies_does_not_overwrite_the_report(tmp_path, monkeypatch):
    run(tmp_path, monkeypatch, ["--restated", "NSE:A"])
    assert not (tmp_path / "restated.json").exists()
