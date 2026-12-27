import pandas as pd

from desk_site import filing, site, stamp
from nifty_analyser import desk


def index(tmp_path, *days):
    pd.DataFrame({"event_time": [stamp(d) for d in days]}).to_parquet(tmp_path / "raw" / "NSE_NIFTY50_INDEX.parquet")


def daily(tmp_path, symbol, days, last_high):
    n = len(days)
    pd.DataFrame({"event_time": days, "open": [100.0] * n, "high": [101.0] * (n - 1) + [last_high], "low": [99.0] * n,
                  "close": [100.0] * n}).to_parquet(tmp_path / "raw" / f"NSE_{symbol}.parquet")


def test_digest_spans_the_weekend_and_stops_at_the_open(tmp_path):
    store = site(tmp_path, [filing(1, "INFY", "2026-12-12 11:00", "Outcome of Board Meeting", "Results approved"),
                            filing(2, "TCS", "2026-12-11 15:00", "Press Release", "before the close"),
                            filing(3, "TCS", "2026-12-14 10:00", "Press Release", "after the open")])
    index(tmp_path, "2026-12-10", "2026-12-11")
    out = desk.run(store, "digest", {"day": "2026-12-14"})
    assert [t[1] for t in out["tiles"]] == ["1", "1", "1"] and out["tables"][0]["rows"][0][1]["text"] == "INFY"
    assert "11 Dec 15:30 to 14 Dec 09:15" in out["notes"][-2] or any("11 Dec 15:30" in n for n in out["notes"])


def test_recap_compares_the_day_with_the_usual_range(tmp_path):
    store = site(tmp_path, [filing(1, "INFY", "2026-12-18 10:00", "Outcome of Board Meeting", "Results")])
    days = list(pd.bdate_range("2026-11-02", "2026-12-18", tz="Asia/Kolkata"))
    index(tmp_path, *[str(d.date()) for d in days])
    daily(tmp_path, "INFY", days, 107.0)
    assert desk.run(store, "recap", {})["tables"][0]["rows"][0][4] == "4.0× usual day range"


def test_results_calendar_counts_only_meetings_announced_before_the_open(tmp_path):
    store = site(tmp_path)
    pd.DataFrame([{"instrument_id": "NSE:INFY", "meeting_date": stamp("2026-12-18"), "available_time": stamp("2026-12-01 10:00"), "is_results": True},
                  {"instrument_id": "NSE:TCS", "meeting_date": stamp("2026-12-18"), "available_time": stamp("2026-12-18 10:00"), "is_results": True}]
                 ).to_parquet(tmp_path / "raw" / "board_meetings.parquet")
    rows = desk.run(store, "results-calendar", {"days": "1"})["tables"][0]["rows"]
    assert [r[1]["text"] for r in rows] == ["INFY"] and int(rows[0][3]) >= 4 and rows[0][2].endswith("×")


def test_company_memory_reads_the_committed_ledger(tmp_path):
    out = desk.run(site(tmp_path), "memory", {"symbol": "infy"})
    assert len(out["tables"][0]["rows"]) == 8 and out["asof"] <= "2025-11-13"
    assert "No past results days" in desk.run(desk.Store(tmp_path / "processed"), "memory", {"symbol": "ZZZ"})["empty"]
    assert "Type a stock symbol" in desk.run(desk.Store(tmp_path / "processed"), "memory", {"symbol": "<b>"})["empty"]


def test_exchange_queries_are_listed(tmp_path):
    store = site(tmp_path, [filing(1, "INFY", "2026-12-18 10:00", "Clarification", "The Exchange has sought clarification"),
                            filing(2, "TCS", "2026-12-18 10:00", "Press Release", "A new office")])
    assert [r[1]["text"] for r in desk.run(store, "clarifications", {})["tables"][0]["rows"]] == ["INFY"]


def test_results_compare_with_last_year_and_trend(tmp_path):
    store = site(tmp_path)
    ends = pd.date_range("2024-09-30", periods=9, freq="Q", tz="Asia/Kolkata")
    pd.DataFrame({"instrument_id": "NSE:INFY", "event_time": ends, "available_time": ends + pd.Timedelta(days=20), "consolidated": "Consolidated",
                  "revenue": [1000e7, 1000e7, 1000e7, 1000e7, 1100e7, 1100e7, 1100e7, 1100e7, 1320e7], "profit": [-5e7] * 4 + [10e7] * 5}
                 ).to_parquet(tmp_path / "raw" / "fundamentals_nifty50.parquet")
    out = desk.run(store, "results", {"symbol": "INFY"})
    revenue, profit = out["tables"][0]["rows"]
    assert revenue[1:] == ["₹1,320 crore", "+20.0%", "+20.0%", "+10.0%", "+10.0 points"]
    assert profit[2] == "0.0%" and profit[4] == "–"              # growth from a loss has no percentage
    assert "revenue ₹1,320 crore (+20.0% on a year earlier)" in out["notes"][0] or "revenue ₹1,320 crore" in " ".join(out["notes"])
