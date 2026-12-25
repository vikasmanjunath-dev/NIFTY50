"""Red-team rounds (T-339 to T-341, docs/reports/red_team.md): each test is one thing the app could be made to state that was false."""
import json

import pandas as pd

from nifty_analyser.ops.market500 import Market500
from nifty_analyser.ops.web import WEB_DIR

DAY = pd.Timestamp("2026-01-09", tz="Asia/Kolkata")
FIGURES = ("close", "ret", "market_part", "sector_part", "own_part", "gap", "intraday", "surprise", "rel_volume", "rel_trades",
           "close_vs_vwap", "delivery_pct", "delivery_vs_usual", "dist_52w_high", "dist_52w_low")


def page(name: str) -> str:
    return (WEB_DIR / name).read_text()


def m500_store(folder):
    rows = [{"symbol": s, "segment": "large", "sector": "IT", "event_time": DAY, "in_universe": inside, "suspect": bad,
             "limit_day": False, **dict.fromkeys(FIGURES, 0.01)}
            for s, inside, bad in (("INFY", True, False), ("BADBAR", True, True), ("THIN", False, False))]
    pd.DataFrame(rows).to_parquet(folder / "m500_days.parquet")
    pd.DataFrame({"segment": ["large"], "event_time": [DAY], "up": [1], "down": [0], "stocks": [1], "median_ret": [0.01],
                  "dispersion": [0.0]}).to_parquet(folder / "m500_breadth.parquet")
    (folder / "m500_forecast.json").write_text(json.dumps({"date": "2026-01-09", "stocks": {"INFY": {"prob_above_usual": 0.7}}}))


def test_round1_window_count_is_not_called_the_whole_record():
    assert "windows on record" not in page("app.js")


def test_round1_stocks_left_out_for_bad_data_are_not_called_thinly_traded(tmp_path):
    m500_store(tmp_path)
    day = Market500(tmp_path, tmp_path).day()
    assert (day["tracked"], day["counted"], day["unverified"]) == (3, 1, 1)
    assert "d.unverified" in page("market500.js")


def test_round1_next_weekday_is_not_headed_as_a_session():
    assert "Before ${b.next_weekday}" not in page("market500.js")
