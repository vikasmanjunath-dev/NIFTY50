"""B-306: NSE filters board meetings on the meeting date, so asking only up to today drops every announced, upcoming one."""
import pandas as pd
import pytest

from scripts import backfill_board_meetings as fifty
from scripts import backfill_meetings500 as wide


def test_the_fetch_asks_well_past_today(monkeypatch):
    asked = []
    monkeypatch.setattr(fifty, "_http_get_json", lambda url, **kw: asked.append(url) or [])
    monkeypatch.setattr(fifty.time, "sleep", lambda _: None)
    with pytest.raises(SystemExit):          # nothing came back, so nothing is written
        fifty.main()
    until = pd.to_datetime(asked[0].rsplit("=", 1)[1], format="%d-%m-%Y")
    assert until > pd.Timestamp.now() + pd.Timedelta(days=90)


