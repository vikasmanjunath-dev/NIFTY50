"""B-303: a date with no stored closes must not overwrite the last price check."""
import pandas as pd
import pytest

from scripts import check_nse_daily as chk


@pytest.mark.parametrize("day", ["2026-12-27", "abc"])
def test_date_without_closes_writes_nothing(day, monkeypatch, tmp_path):
    bars = pd.DataFrame({"event_time": pd.to_datetime(["2026-12-18"]), "instrument_id": ["NSE:TCS"], "close": [1.0]})
    monkeypatch.setattr(chk, "load_universe_bars", lambda: bars)
    monkeypatch.setattr(chk, "nse_rows", lambda _: pytest.fail("nothing to fetch"))
    monkeypatch.setattr(chk, "DATA_PROCESSED_DIR", tmp_path)
    monkeypatch.setattr("sys.argv", ["check_nse_daily.py", day])
    with pytest.raises(SystemExit, match="2026-12-18"):
        chk.main()
    assert not list(tmp_path.iterdir())
