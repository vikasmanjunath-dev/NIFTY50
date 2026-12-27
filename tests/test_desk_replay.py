import numpy as np
import pandas as pd
import pytest

from desk_site import filing, site
from nifty_analyser import desk
from nifty_analyser.desk import bars as b

DAYS = [str(d.date()) for d in pd.bdate_range(end="2026-12-18", periods=25)]
NAMES = ["HOT", "CALM", "AA", "BB", "CC", "DD"]


def write_bars(tmp_path, today_rows=75):
    """25 sessions of flat bars; on the last day HOT is three times as wide and ten times as heavy, CALM a tenth as wide."""
    out = []
    for i, day in enumerate(DAYS):
        t = pd.date_range(f"{day} 09:15", periods=75, freq="5min", tz="Asia/Kolkata")
        for s in NAMES:
            last = i == len(DAYS) - 1
            width = 3.0 if last and s == "HOT" else 0.1 if last and s == "CALM" else 1.0
            vol = np.full(75, 1000.0 if not (last and s == "HOT") else 10000.0) + (np.arange(75) % 3) * (i % 5)
            vol[0] = 0
            d = pd.DataFrame({"symbol": s, "event_time": t, "open": 100.0, "high": 100 + width / 2, "low": 100 - width / 2, "close": 100.0, "volume": vol})
            out.append(d.iloc[: today_rows if last else 75])
    folder = tmp_path / "raw" / "intraday_bars" / "interval=5m"
    folder.mkdir(parents=True)
    pd.concat(out).to_parquet(folder / "2026-12.parquet")
    pd.DataFrame({"symbol": NAMES, "sector": "Test"}).to_parquet(tmp_path / "processed" / "i500_states.parquet")


@pytest.fixture
def store(tmp_path):
    s = site(tmp_path, [filing(1, "AA", "2026-12-18 09:20", "Press Release", "news")])
    write_bars(tmp_path)
    return s


def rows(store, key, **args):
    out = desk.run(store, key, args)
    assert "empty" not in out, out["empty"]
    return out


def test_in_play_and_quiet_rank_the_planted_stocks(store):
    assert rows(store, "inplay")["tables"][0]["rows"][0][1]["text"] == "HOT"
    assert rows(store, "surprise")["tables"][0]["rows"][0][0]["text"] == "HOT"
    assert [r[0]["text"] for r in rows(store, "quiet")["tables"][0]["rows"]] == ["CALM"]
    assert "nonews" not in desk.CARDS                    # the measurement failed: no such alert
    assert "HOT" in {r[0]["text"] for r in rows(store, "spikes")["tables"][0]["rows"]}


def test_nothing_after_the_chosen_time_is_read(store, tmp_path):
    early = b.view(store, "", "09:30")
    assert early.n == 3 and early.high.shape[0] == 3 and early.usual_range.shape[0] == 3
    (tmp_path / "cut").mkdir()
    cut = site(tmp_path / "cut", [filing(1, "AA", "2026-12-18 09:20", "Press Release", "news")])
    write_bars(tmp_path / "cut", today_rows=3)
    for key in ("inplay", "surprise"):
        assert rows(store, key, at="09:30")["tables"] == rows(cut, key, at="09:30")["tables"]


def test_stock_cards_and_bad_input(store):
    assert rows(store, "gap", symbol="HOT")["tiles"][0][1] == "0.00%"
    assert rows(store, "cone", symbol="HOT")["tiles"][0][1].startswith("₹")
    assert len(rows(store, "touch", symbol="HOT")["tables"][0]["rows"]) == 2
    assert rows(store, "volume", symbol="HOT")["tiles"][2][1] == "10.0×"
    assert rows(store, "why", symbol="AA")["tables"][0]["rows"][0][1]["text"] == "AA"
    assert rows(store, "tape")["tables"][0]["rows"][0][0] == "Test"
    assert "Write the time" in desk.run(store, "surprise", {"at": "soon"})["empty"]
    assert "No 5-minute bars are stored for ZZZ" in desk.run(store, "gap", {"symbol": "ZZZ"})["empty"]
    assert "earlier sessions are needed" in desk.run(store, "surprise", {"day": DAYS[3]})["empty"]


def test_a_replayed_board_sees_only_filings_already_out(tmp_path):
    s = site(tmp_path, [filing(1, "AA", "2026-12-18 14:00", "Press Release", "later in the day"), filing(2, "BB", "2026-12-17 19:00", "Press Release", "evening")])
    write_bars(tmp_path)
    filed = {r[1]["text"]: r[5] for r in rows(s, "inplay")["tables"][0]["rows"]}
    assert filed["AA"] == "none stored" and filed["BB"] == "press release"


def test_an_ex_date_is_not_a_fall(tmp_path):
    import json

    s = site(tmp_path)
    write_bars(tmp_path)
    (tmp_path / "raw" / "corporate_actions.json").write_text(json.dumps([{"symbol": "AA", "series": "EQ", "exDate": "18-Dec-2026",
                                                                          "subject": "Face Value Split From Rs 10/- To Rs 5/-"}]))
    v = b.view(s)
    assert v.prev_close[v.idx("AA")] == pytest.approx(50) and v.prev_close[v.idx("BB")] == pytest.approx(100)
