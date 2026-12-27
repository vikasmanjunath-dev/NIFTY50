import importlib.util
import json
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

from desk_site import filing, site
from nifty_analyser import desk
from nifty_analyser.desk import grammar, ordersize
from test_desk_replay import DAYS, write_bars

ROOT = Path(__file__).resolve().parents[1]


def script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_amounts_need_a_rupee_sign_and_a_unit():
    assert ordersize.amounts("wins order of Rs. 1,407 crores") == [1407e7]
    assert ordersize.amounts("worth INR 25 lakh and ₹3 million") == [25e5, 3e6]
    assert ordersize.amounts("order worth $20 million, 500 units") == []
    assert ordersize.amounts("Rs 1.2 lakh crore") == [1.2e12]
    assert ordersize.CHARGE.search("Order of GST authority raising demand valued at Rs 10 crore")


def test_orders_show_share_of_a_year_of_revenue(tmp_path):
    store = site(tmp_path, [filing(1, "HOT", "2026-12-18 10:00", "Bagging/Receiving of orders/contracts", "HOT wins order worth Rs 100 crore"),
                            filing(2, "CALM", "2026-12-18 10:00", "Bagging/Receiving of orders/contracts", "CALM wins a large order")])
    q = pd.to_datetime(["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]).tz_localize("Asia/Kolkata")
    pd.DataFrame({"instrument_id": "NSE:HOT", "event_time": q, "available_time": q + pd.Timedelta(days=30), "consolidated": "Consolidated",
                  "revenue": 250e7}).to_parquet(tmp_path / "raw" / "fundamentals_nifty50.parquet")
    out = desk.run(store, "orders", {})
    assert out["tables"][0]["rows"][0][2:5] == ["₹100 crore", "10.0%", "four quarters to Sep 2026"]
    assert out["notes"][0].startswith("1 order filings")


def test_what_changed_compares_the_same_category(tmp_path):
    store = site(tmp_path, [filing(1, "INFY", "2026-11-01 10:00", "Credit Rating", "rating AA reaffirmed stable"),
                            filing(2, "INFY", "2026-12-01 10:00", "Credit Rating", "rating AA reaffirmed negative")])
    row = desk.run(store, "changed", {"symbol": "INFY"})["tables"][0]["rows"][0]
    assert row[3:] == ["negative", "stable"]


def test_scanner_grammar_refuses_what_it_does_not_know(tmp_path):
    assert grammar.parse("large and up 1.5% and volume 3x and no news") == [("segment", "large"), ("up", "1.5"), ("volume", "3"), ("nofiling", "")]
    store = site(tmp_path)
    write_bars(tmp_path)
    assert "not understood" in desk.run(store, "scan", {"scan": "up 1% and will rise"})["empty"]
    out = desk.run(store, "scan", {"scan": "volume 5x and no filing"})
    assert [r[0]["text"] for r in out["tables"][0]["rows"]] == ["HOT"]
    assert "No segment list" in desk.run(store, "scan", {"scan": "large"})["empty"]


def test_backtest_never_reads_the_holdout_and_counts_rules(tmp_path):
    store = site(tmp_path)
    days = pd.bdate_range("2024-01-01", "2026-06-30", tz="Asia/Kolkata")
    close = 100 + (np.arange(len(days)) % 5 == 0) * 5.0
    pd.DataFrame({"event_time": days, "open": 100.0, "high": 106.0, "low": 99.0, "close": close, "volume": 1000.0}).to_parquet(tmp_path / "raw" / "NSE_AA.parquet")
    out = desk.run(store, "backtest", {"rule": "up 3%"})
    assert out["asof"] <= "2025-11-13" and all(d.index.max() <= "2025-11-13" for d in store._cache["backtest"][1])
    assert out["tiles"][1][1] == "1" and out["notes"][0].startswith("Not shown")
    assert desk.run(store, "backtest", {"rule": "up 3%"})["tiles"][1][1] == "1"
    assert desk.run(store, "backtest", {"rule": "up 4%", "side": "short"})["tiles"][1][1] == "2"
    assert "not understood" in desk.run(store, "backtest", {"rule": "tomorrow close higher"})["empty"]
    assert len((tmp_path / "processed" / "ops" / "desk_rules_tried.jsonl").read_text().splitlines()) == 2


def test_daily_loss_limit_reports_what_followed(tmp_path):
    head = "symbol,trade_date,trade_type,quantity,price,order_execution_time\n"
    d = "2026-12-18"
    rows = [f"HOT,{d},buy,100,100,{d}T09:20:00", f"HOT,{d},sell,100,90,{d}T09:30:00", f"HOT,{d},buy,10,100,{d}T09:35:00", f"HOT,{d},sell,10,99,{d}T09:40:00"]
    out = desk.run(site(tmp_path), "brake", {"book": head + "\n".join(rows), "limit": "500"})
    assert [t[1] for t in out["tiles"][:2]] == ["1", "1"] and out["tables"][0]["rows"][0][1] == "1"


def test_backtest_restates_for_a_bonus():
    from nifty_analyser.desk import backtest
    days = ["2025-01-01", "2025-01-02"]
    d = pd.DataFrame({"open": [100.0, 80.0], "high": [101.0, 81.0], "low": [99.0, 79.0], "close": [100.0, 80.0], "volume": [10.0, 10.0]}, index=days)
    out = backtest.restated(d, pd.DataFrame({"ex_date": [days[1]], "factor": [0.8]}))
    assert not backtest.signals(out, [("down", 10.0)]).any() and backtest.signals(d, [("down", 10.0)]).any()


def test_owner_files_are_asked_for_then_read(tmp_path):
    store = site(tmp_path)
    for key in ("ban", "expiry", "myevents"):
        assert "data/raw/owner/" in desk.run(store, key, {})["empty"]
    (tmp_path / "raw" / "owner").mkdir()
    (tmp_path / "raw" / "owner" / "expiries.csv").write_text("date,what\n2026-12-18,index weekly\n2026-12-31,monthly\n")
    (tmp_path / "raw" / "owner" / "fno_ban.csv").write_text("date,symbol\n2026-12-10,AA\n2026-12-17,BB\n")
    (tmp_path / "raw" / "owner" / "events.csv").write_text("wrong\n1\n")
    assert desk.run(store, "expiry", {})["tiles"][0][1] == "expiry"
    ban = desk.run(store, "ban", {})
    assert [r[0]["text"] for r in ban["tables"][0]["rows"]] == ["BB"] and ban["asof"] == "2026-12-17"
    assert "could not be read" in desk.run(store, "myevents", {})["empty"]


def test_deals_file_is_read_with_later_price(tmp_path):
    store = site(tmp_path)
    days = pd.bdate_range("2026-12-01", "2026-12-18", tz="Asia/Kolkata")
    pd.DataFrame({"event_time": days, "close": 100.0 + np.arange(len(days))}).to_parquet(tmp_path / "raw" / "NSE_AA.parquet")
    csv = 'Date,Symbol,Client Name,Buy/Sell,Quantity Traded,Trade Price / Wght. Avg. Price\n01-DEC-2026,AA,SOME FUND,BUY,"1,000",100\n'
    row = desk.run(store, "deals", {"book": csv})["tables"][0]["rows"][0]
    assert row[4] == "₹100,000" and row[5] == "+5.00%"
    assert "needs a column" in desk.run(store, "deals", {"book": "a,b\n1,2"})["empty"]


def test_index_changes_between_stored_copies(tmp_path):
    store = site(tmp_path)
    for day, names in (("2026-12-15", ["AA", "BB"]), ("2026-12-16", ["AA", "CC"])):
        folder = tmp_path / "raw" / "index_lists" / day
        folder.mkdir(parents=True)
        pd.DataFrame({"Symbol": names}).to_csv(folder / "nifty100.csv", index=False)
    rows = desk.run(store, "indexchanges", {})["tables"][0]["rows"]
    assert sorted((r[2], r[3]["text"]) for r in rows) == [("joined", "CC"), ("left", "BB")]


def test_digest_track_record(tmp_path):
    store = site(tmp_path, [filing(1, "AA", "2026-12-17 18:00", "Outcome of Board Meeting", "Financial results")])
    days = pd.bdate_range("2026-09-01", "2026-12-18", tz="Asia/Kolkata")
    pd.DataFrame({"event_time": days, "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0}).to_parquet(tmp_path / "raw" / "NSE_NIFTY50_INDEX.parquet")
    frames = [pd.DataFrame({"symbol": s, "event_time": days, "open": 100.0, "high": [101.0] * (len(days) - 1) + [104.0 if s == "AA" else 101.0], "low": 99.0})
              for s in ("AA", "BB")]
    pd.concat(frames).to_parquet(tmp_path / "processed" / "m500_days.parquet")
    store.now_fn = lambda: pd.Timestamp("2026-12-19 10:00", tz="Asia/Kolkata")      # a session counts once its day is over
    out = desk.run(store, "trackrecord", {})
    assert out["tables"][0]["rows"] == [["2026-12-18", "1", "1", "100%", "50%"]]


def test_delay_script_is_off_by_default_and_measures_new_items(tmp_path, capsys):
    rss = script("rss_delay")
    assert rss.main([]) == 0 and "Off" in capsys.readouterr().out
    xml = b"<rss><channel><item><title>A</title><link>u</link><pubDate>18-Dec-2026 10:00:00</pubDate></item></channel></rss>"
    found = rss.items(xml)
    at = datetime.fromisoformat("2026-12-18T10:02:00+05:30")
    out = tmp_path / "d.csv"
    assert rss.record(out, found, at, first=False) == 1 and rss.record(out, found, at, first=False) == 0
    assert "median 120s" in rss.report(out)


def test_recorder_keeps_first_sight_of_each_bar(tmp_path, capsys):
    rec = script("record_bars")
    assert rec.main([]) == 0 and "Off" in capsys.readouterr().out
    bars = pd.DataFrame({"symbol": "AA", "event_time": pd.to_datetime(["2026-12-18 09:15", "2026-12-18 09:16"]).tz_localize("Asia/Kolkata"), "close": [1.0, 2.0]})
    first = pd.Timestamp("2026-12-18 09:16", tz="Asia/Kolkata")
    assert rec.add(tmp_path, bars, first) == 1 and rec.add(tmp_path, bars, first + pd.Timedelta(minutes=1)) == 1
    assert pd.read_parquet(tmp_path / "2026-12-18.parquet").received.iloc[0] == first
