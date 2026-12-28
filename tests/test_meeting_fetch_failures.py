"""B-315, B-316: a board-meeting request that fails must not erase stored dates, or be recorded as a company with none."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backfill_board_meetings as fifty
import backfill_meetings500 as rest
from nifty_analyser.documents import ingest

RECORD = {"bm_date": "05-Jan-2027", "bm_timestamp": "20-Dec-2026 10:00:00", "bm_purpose": "Financial Results"}


def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise OSError("refused")
    monkeypatch.setattr(ingest.urllib.request, "urlopen", refuse)
    monkeypatch.setattr(ingest.time, "sleep", lambda s: None)


def test_a_failed_company_keeps_its_stored_meetings(tmp_path, monkeypatch):
    ids = fifty.ingestible_instrument_ids()
    broken = fifty.get_instrument(ids[0])
    old = fifty.normalise([RECORD], ids[0])
    monkeypatch.setattr(fifty, "OUT", tmp_path / "m.parquet")
    old.to_parquet(fifty.OUT, index=False)
    real = ingest._http_get_json
    no_network(monkeypatch)
    bad = {broken.symbol, *broken.aliases}
    monkeypatch.setattr(fifty, "_http_get_json", lambda url, **kw: real(url, **kw) if any(f"symbol={fifty.quote(s)}&" in url for s in bad) else [RECORD])
    monkeypatch.setattr(fifty.time, "sleep", lambda s: None)
    with pytest.raises(SystemExit, match="stored dates are kept"):
        fifty.main()
    assert ids[0] in set(pd.read_parquet(fifty.OUT).instrument_id)


def test_a_failed_company_is_asked_again(tmp_path, monkeypatch):
    pd.DataFrame({"symbol": ["ZZZ"], "in_universe": [True], "segment": ["small"]}).to_parquet(tmp_path / "bars500.parquet")
    monkeypatch.setattr(rest, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr(rest, "OUT", tmp_path / "m.parquet")
    monkeypatch.setattr(rest, "DONE", tmp_path / "done.json")
    monkeypatch.setattr(sys, "argv", ["x"])
    no_network(monkeypatch)
    monkeypatch.setattr(rest.time, "sleep", lambda s: None)
    assert rest.main() == 1
    assert not rest.DONE.exists() or "ZZZ" not in json.loads(rest.DONE.read_text())
