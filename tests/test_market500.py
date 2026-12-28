from pathlib import Path
import re
import sys

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from nifty_analyser.features.daily_move import breadth, measures
from nifty_analyser.ops.api import create_app
from nifty_analyser.ops.market500 import Market500
from nifty_analyser.ops.refresh import Refresher
from nifty_analyser.ops.web import WebData, attach_web
from tests.test_web import Ctx


@pytest.fixture
def client(tmp_path):
    days = pd.date_range("2026-01-01", periods=45, freq="B", tz="Asia/Kolkata")
    rows = []
    for sym, seg, sec in (("AAA", "large", "IT"), ("BBB", "mid", "IT"), ("CCC", "small", "Power")):
        close = 100.0
        for i, d in enumerate(days):
            prev, close = close, close * (1.2 if (sym == "CCC" and i == 44) else 1 + 0.002 * ((i * 7) % 5 - 2))
            rows.append(dict(symbol=sym, segment=seg, sector=sec, event_time=d, in_universe=True, suspect=False, limit_day=sym == "CCC" and i == 44,
                             open=prev, high=close * 1.01, low=prev * 0.99, close=close, vwap=close, volume=1000.0 * (5 if i == 44 else 1), trades=10.0,
                             delivery_pct=50.0))
    m = measures(pd.DataFrame(rows))
    m[["symbol", "segment", "sector", "event_time", "close", "in_universe", "limit_day", "suspect", "ret", "market_part", "sector_part", "own_part", "gap",
       "intraday", "surprise", "rel_volume", "rel_trades", "close_vs_vwap", "delivery_pct", "delivery_vs_usual", "dist_52w_high", "dist_52w_low"]
      ].to_parquet(tmp_path / "m500_days.parquet")
    breadth(m).to_parquet(tmp_path / "m500_breadth.parquet")
    pd.DataFrame({"instrument_id": ["NSE:CCC", "NSE:CCC", "NSE:AAA"], "doc_id": ["1", "2", "3"], "event_time": [days[44]] * 2 + [days[0]],
                  "category": ["Outcome of Board Meeting", "Outcome of Board Meeting", "Other"], "headline": ["a", "b", "c"]}).to_parquet(tmp_path / "announcements500.parquet")
    ctx = Ctx(tmp_path)
    app = attach_web(create_app(ctx), ctx, WebData(ctx, tmp_path, tmp_path, tmp_path), Refresher([sys.executable, "-c", "print(1)"]),
                     market500=Market500(tmp_path, tmp_path))
    return TestClient(app, base_url="http://127.0.0.1")


def test_day_page_counts_and_neutral_wording(client):
    d = client.get("/api/m500/day").json()
    assert {s["segment"]: s["stocks"] for s in d["segments"]} == {"large": 1, "mid": 1, "small": 1}
    assert 0 < d["counted"] <= d["tracked"]   # the page says how many tracked stocks its figures leave out
    texts = " ".join(u["text"] for u in d["unusual"]) + d["note"]
    assert d["unusual"][0]["symbol"] == "CCC" and "times its usual daily move" in texts
    assert d["unusual"][0]["filings"] == ["Outcome of Board Meeting"] and "Filed" not in texts   # listed once, never as a cause
    assert not re.search(r"because|due to|caused|will rise|will fall|buy|sell|bullish|bearish", texts, re.I)


def test_stock_page_warns_for_small_caps_and_rejects_unknown(client):
    s = client.get("/api/m500/stock/ccc").json()
    assert "price limits" in s["warning"] and s["latest"]["limit_day"] and len(s["series"]) == 45
    assert client.get("/api/m500/stock/AAA").json()["warning"] is None
    assert client.get("/api/m500/stock/NOPE").status_code == 404


def test_screen_filters_pages_sorts_and_exports(client):
    r = client.get("/api/m500/screen", params={"segment": "small"}).json()
    assert r["total"] == 1 and r["rows"][0]["symbol"] == "CCC"
    assert client.get("/api/m500/screen", params={"sort": "evil"}).status_code == 400
    assert client.get("/api/m500/screen", params={"sector": "IT", "sort": "ret"}).json()["total"] == 2
    csv = client.get("/api/m500/screen.csv").text.splitlines()
    assert csv[0].startswith("symbol,") and len(csv) == 4


def test_name_sort_runs_a_to_z_and_measures_run_largest_first(client):
    assert [r["symbol"] for r in client.get("/api/m500/screen", params={"sort": "symbol"}).json()["rows"]] == ["AAA", "BBB", "CCC"]
    assert client.get("/api/m500/screen", params={"sort": "ret"}).json()["rows"][0]["symbol"] == "CCC"


def test_screen_rejects_bad_segment_and_page(client):
    assert client.get("/api/m500/screen", params={"segment": "huge"}).status_code == 400
    assert client.get("/api/m500/screen", params={"page": -1}).status_code == 422
    assert client.get("/api/m500/screen", params={"page": 99}).json()["rows"] == []


def test_csv_quotes_commas_and_defuses_formulas():
    from nifty_analyser.ops.web import _csv
    out = _csv([{"symbol": "=X", "sector": "Oil, Gas & \"Fuel\"", "ret": -0.05, "gap": None}])
    assert out == 'symbol,sector,ret,gap\n\'=X,"Oil, Gas & ""Fuel""",-0.05,\n'


def test_front_end_guards_missing_values_and_stale_answers():
    from nifty_analyser.ops.web import WEB_DIR
    js = (WEB_DIR / "market500.js").read_text()
    assert "l.surprise == null ? null : Math.abs(l.surprise)" in js
    assert "mine !== latest" in js and "split(\",\")" not in js


def test_the_coverage_line_names_the_real_rule_for_leaving_stocks_out():
    page = (Path(__file__).resolve().parents[1] / "nifty_analyser" / "web" / "market500.js").read_text()
    rule = (Path(__file__).resolve().parents[1] / "nifty_analyser" / "data" / "universe500.py").read_text()
    assert "750 most traded" in page and "top: int = 750" in rule and "window: int = 126" in rule   # ~six months of sessions


def test_stale_data_is_flagged_and_a_half_written_forecast_file_does_not_break_the_page(client, tmp_path):
    assert client.get("/api/m500/day").json()["age_days"] > 3          # the fixture's last day is long past
    (tmp_path / "m500_forecast.json").write_text("{not json")
    assert client.get("/api/m500/stock/AAA").status_code == 200


def _brief_frame(tmp_path, big_move=None):
    days = pd.date_range("2026-01-01", periods=40, freq="B", tz="Asia/Kolkata")
    rows = []
    for k, (sym, sec) in enumerate((("AAA", "IT"), ("BBB", "IT"), ("CCC", "IT"), ("DDD", "Power"), ("EEE", "Power"), ("FFF", "Power"))):
        close = 100.0
        for i, d in enumerate(days):
            prev = close
            move = 1 + 0.002 * ((i * (k + 3)) % 5 - 2)
            if i == 39 and sym == "AAA":
                move = 1.09                                     # a real 9% day with unusual volume
            if i == 39 and sym == big_move:
                move = 0.5                                      # a bonus the data does not know about
            close = prev * move
            rows.append(dict(symbol=sym, segment="large", sector=sec, event_time=d, in_universe=True, suspect=False, limit_day=False, open=prev,
                             high=max(prev, close) * 1.01, low=min(prev, close) * 0.99, close=close, vwap=close, volume=1000.0 * (6 if (i == 39 and sym == "AAA") else 1),
                             trades=10.0, delivery_pct=50.0))
    m = measures(pd.DataFrame(rows))
    m[["symbol", "segment", "sector", "event_time", "open", "high", "low", "close", "volume", "in_universe", "limit_day", "suspect", "ret", "market_part", "sector_part",
       "own_part", "gap", "intraday", "surprise", "rel_volume", "rel_trades", "close_vs_vwap", "delivery_pct", "delivery_vs_usual", "dist_52w_high", "dist_52w_low"]
      ].to_parquet(tmp_path / "m500_days.parquet")
    return Market500(tmp_path, tmp_path)


def test_brief_names_what_stood_out_with_a_usual_day_and_no_advice_words(tmp_path):
    from nifty_analyser.ops.wording import banned
    b = _brief_frame(tmp_path).brief()
    assert b["date"] == "2026-02-26" or b["date"].startswith("2026-")
    syms = [r["symbol"] for r in b["in_play"]]
    assert "AAA" in syms
    a = next(r for r in b["in_play"] if r["symbol"] == "AAA")
    assert a["usual_range"]["n"] == 20 and a["usual_range"]["low"] <= a["usual_range"]["median"] <= a["usual_range"]["high"]
    assert a["usual_volume"]["median"] == 1000.0
    assert banned(b["note"]) == []


def test_a_move_that_looks_like_an_unadjusted_action_is_listed_apart(tmp_path):
    b = _brief_frame(tmp_path, big_move="DDD").brief()
    assert [u["symbol"] for u in b["unverified"]] == ["DDD"]
    assert "DDD" not in [r["symbol"] for r in b["in_play"] + b["leaders"] + b["laggards"]]


def test_history_is_one_row_a_week(client):
    d = client.get("/api/m500/history", params={"segment": "small"}).json()
    assert len(d["weeks"]) == 10 and sum(w["days"] for w in d["weeks"]) >= 44 and all(w["stocks"] == 1 and 0 <= w["share_up"] <= 1 for w in d["weeks"])
    assert d["weeks"][-1]["week_to"] == "2026-03-04" and d["weeks"][-1]["highs"] == 0   # 45 days: no 52-week figure yet
    assert client.get("/api/m500/history", params={"segment": "tiny"}).status_code == 400


def test_sector_medians_match_a_hand_computation(client, tmp_path):
    rows = {r["sector"]: r for r in client.get("/api/m500/sectors").json()["rows"]}
    d = pd.read_parquet(tmp_path / "m500_days.parquet")
    last5 = sorted(d.event_time.unique())[-5:]
    by_hand = [(1 + d[(d.symbol == s) & d.event_time.isin(last5)].ret).prod() - 1 for s in ("AAA", "BBB")]
    assert rows["IT"]["names"] == 2 and rows["IT"]["few"] and rows["IT"]["n_5"] == 2
    assert abs(rows["IT"]["median_5"] - sum(by_hand) / 2) < 1e-12 and rows["Power"]["up_1"] == 1.0


def test_week_lists_usual_size_breaks_and_meetings_either_side(client, tmp_path):
    day = lambda s: pd.Timestamp(s, tz="Asia/Kolkata")
    pd.DataFrame({"instrument_id": ["NSE:AAA", "NSE:BBB", "NSE:CCC"], "meeting_date": [day("2026-03-02"), day("2026-03-09"), day("2026-04-20")],
                  "is_results": [True, False, True]}).to_parquet(tmp_path / "board_meetings500.parquet")
    d = client.get("/api/m500/week").json()
    assert (d["from"], d["to"]) == ("2026-02-26", "2026-03-04") and d["breaks"][0]["symbol"] == "CCC" and d["breaks"][0]["times"] >= 3
    assert d["results"] == [{"symbol": "AAA", "date": "2026-03-02", "results": True}] and d["ahead"] == [{"symbol": "BBB", "date": "2026-03-09", "results": False}]


def test_an_amount_is_set_against_the_median_of_the_last_60_sessions(tmp_path):
    from nifty_analyser.ops.market500 import Market500

    days = pd.date_range("2026-01-01", periods=70, tz="Asia/Kolkata")
    pd.DataFrame({"symbol": "AAA", "event_time": days, "turnover_lacs": [1000.0] * 10 + [10.0] * 60}).to_parquet(tmp_path / "bars500.parquet")
    rows = Market500(tmp_path, tmp_path).usual_trading({"AAA": 10_000.0, "ZZZ": 5.0})["rows"]
    assert len(rows) == 1 and rows[0]["sessions"] == 60 and rows[0]["median_turnover"] == 1e6 and rows[0]["share"] == 0.01


def test_short_history_is_said_only_under_a_year(tmp_path):
    from nifty_analyser.ops.listing import short_history

    days = pd.date_range("2025-01-01", periods=260, tz="Asia/Kolkata")
    pd.concat([pd.DataFrame({"symbol": "NEW", "event_time": days[:40]}), pd.DataFrame({"symbol": "OLD", "event_time": days})]).to_parquet(tmp_path / "bars500.parquet")
    assert short_history(tmp_path, tmp_path, "NEW") is None          # no listing file
    (tmp_path / "equity_list.csv").write_text("SYMBOL, DATE OF LISTING\nNEW,06-OCT-2025\nOLD,06-OCT-2008\n")
    assert short_history(tmp_path, tmp_path, "NEW") == {"listed": "2025-10-06", "sessions": 40}
    assert short_history(tmp_path, tmp_path, "OLD") is None and short_history(tmp_path, tmp_path, "NOPE") is None


def test_brief_reports_meetings_up_to_the_next_session_past_weekends_and_listed_holidays(tmp_path):
    page = _brief_frame(tmp_path)                              # B-325: a meeting on a closed day was never mentioned
    last = pd.Timestamp(page.brief()["date"])
    after = pd.date_range(last + pd.Timedelta(days=1), periods=10)
    first_weekday = next(d for d in after if d.weekday() < 5)
    (tmp_path / "holidays.txt").write_text(f"{first_weekday.date()}\n")
    session = next(d for d in after if d.weekday() < 5 and d > first_weekday)
    pd.DataFrame({"instrument_id": ["NSE:AAA"], "meeting_date": [first_weekday.tz_localize("Asia/Kolkata")], "is_results": [True]}
                 ).to_parquet(tmp_path / "board_meetings500.parquet")
    b = _brief_frame(tmp_path).brief()
    a = next(r for r in b["in_play"] if r["symbol"] == "AAA")
    assert b["next_weekday"] == str(session.date())
    assert a["meeting_next_day"] and a["meeting_on"] == str(first_weekday.date())
