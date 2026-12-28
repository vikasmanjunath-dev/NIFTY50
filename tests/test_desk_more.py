import pandas as pd

from desk_site import site
from nifty_analyser import desk
from test_desk_replay import DAYS, write_bars

HEAD = "symbol,trade_date,trade_type,quantity,price,order_execution_time\n"


def book(days):
    out = []
    for d in days:
        out += [f"HOT,{d},buy,10,100,{d}T09:20:00", f"HOT,{d},sell,10,99,{d}T09:30:00",
                f"HOT,{d},buy,30,100,{d}T09:35:00", f"HOT,{d},sell,30,101,{d}T09:50:00"]
    return HEAD + "\n".join(out)


def test_trade_patterns_show_what_follows_a_loss(tmp_path):
    out = desk.run(site(tmp_path), "mytrades", {"book": book(DAYS[-3:])})
    assert out["tiles"][0][1] == "6"
    loss = out["tables"][2]["rows"][0]
    assert loss[:4] == ["after a loss", "3", "₹3,000", "5 min"]
    assert "3 times you re-entered" in out["notes"][1]
    assert "Choose your trade book" in desk.run(desk.Store(tmp_path / "processed"), "mytrades", {})["empty"]
    assert "could not be read" in desk.run(desk.Store(tmp_path / "processed"), "mytrades", {"book": "a,b\n1,2"})["empty"]


def test_execution_compares_with_the_day_average(tmp_path):
    store = site(tmp_path)
    write_bars(tmp_path)
    out = desk.run(store, "execution", {"book": HEAD + f"HOT,{DAYS[-1]},buy,10,101,{DAYS[-1]}T09:20:00"})
    assert out["tiles"][0][1] == "+100.0 bps"
    assert "None of the fills" in desk.run(store, "execution", {"book": HEAD + "HOT,2020-01-01,buy,1,1,"})["empty"]


def test_limits_delivery_and_peers(tmp_path):
    store = site(tmp_path)
    write_bars(tmp_path)
    pd.DataFrame({"symbol": ["HOT", "CALM"], "sector": "Test", "event_time": pd.Timestamp("2026-12-18", tz="Asia/Kolkata"), "limit_day": [True, False],
                  "ret": [0.2, 0.0], "delivery_pct": [80.0, 40.0], "delivery_vs_usual": [30.0, -5.0], "rel_volume": [4.0, 1.0], "suspect": False}
                 ).to_parquet(tmp_path / "processed" / "m500_days.parquet")
    assert [r[0]["text"] for r in desk.run(store, "limits", {})["tables"][0]["rows"]] == ["HOT"]
    assert desk.run(store, "delivery", {})["tables"][0]["rows"][0][2] == "+30 points"
    assert desk.run(store, "sympathy", {"symbol": "CALM"})["tables"][0]["rows"][0][0]["text"] == "HOT"


def test_event_study_stops_at_the_holdout_and_counts_random_picks(tmp_path):
    store = site(tmp_path)
    days = pd.bdate_range("2025-01-01", "2026-06-30", tz="Asia/Kolkata")
    for name in ("AA", "BB", "CC", "DD", "EE"):          # only AA has heavy days, so random picks on those dates are mostly quiet names
        heavy = [name == "AA" and i % 5 == 0 for i in range(len(days))]
        wide = [3.0 if i and heavy[i - 1] else 1.0 for i in range(len(days))]      # a heavy day is followed by a wide one
        pd.DataFrame({"event_time": days, "open": 100.0, "high": [100 + w for w in wide], "low": 99.0, "close": 100.0,
                      "volume": [10000.0 if h else 1000.0 for h in heavy]}).to_parquet(tmp_path / "raw" / f"NSE_{name}.parquet")
    out = desk.run(store, "eventstudy", {"than": "3"})
    assert out["asof"] == "2025-11-13" and store._cache["panel"].day.max() <= "2025-11-13"
    assert out["tables"][0]["rows"][0][4] == "0 of 1,000"
    assert "too few" in desk.run(store, "eventstudy", {"than": "900"})["empty"]


def test_analogs_read_nothing_from_the_holdout(tmp_path):
    store = site(tmp_path)
    write_bars(tmp_path)
    folder = tmp_path / "raw" / "intraday_research" / "interval=5m"
    folder.mkdir(parents=True)
    rows = []
    for d in [*pd.bdate_range(end="2025-11-13", periods=120), *pd.bdate_range("2026-03-02", periods=3)]:
        t = pd.date_range(f"{d.date()} 09:15", periods=75, freq="5min", tz="Asia/Kolkata")
        rows.append(pd.DataFrame({"symbol": "HOT", "event_time": t, "open": 100.0, "high": 101.0, "low": 99.0, "close": 100.0}))
    pd.concat([r for r in rows if r.event_time.iloc[0].year == 2025]).to_parquet(folder / "2025-11.parquet")
    pd.concat([r for r in rows if r.event_time.iloc[0].year == 2026]).to_parquet(folder / "2026-03.parquet")
    out = desk.run(store, "analogs", {"symbol": "HOT", "at": "10:30"})
    assert max(r[0] for r in out["tables"][0]["rows"]) <= "2025-11-13" and out["tiles"][2][2] == "n=120"


def test_trainer_hands_over_the_day_and_a_charge_rate(tmp_path):
    store = site(tmp_path)
    write_bars(tmp_path)
    out = desk.run(store, "trainer", {"symbol": "HOT"})
    w = out["widget"]
    assert len(w["bars"]) == 75 and w["bars"][0][0] == "09:20" and w["bars"][-1][0] == "15:30" and 0 < w["rate"] < 0.001


def test_digest_keeps_to_the_attention_budget_and_mutes(tmp_path):
    from desk_site import filing, stamp

    store = site(tmp_path, [filing(n, s, "2026-12-18 07:00", "Outcome of Board Meeting", "results") for n, s in enumerate(("AA", "BB", "CC"))]
                 + [filing(9, "DD", "2026-12-18 07:00", "Updates", "Resignation of the statutory auditor")])
    pd.DataFrame({"event_time": [stamp("2026-12-17")]}).to_parquet(tmp_path / "raw" / "NSE_NIFTY50_INDEX.parquet")
    assert len(desk.run(store, "digest", {"most": "2"})["tables"][0]["rows"]) == 2
    muted = desk.run(store, "digest", {"mute": "results / board outcome"})
    assert [r[1]["text"] for r in muted["tables"][0]["rows"]] == ["DD"] and muted["widget"]["lines"][0].startswith("DD")


def test_trainer_carries_filing_times_and_wipe_clears_desk_settings(tmp_path):
    from pathlib import Path

    from desk_site import filing

    store = site(tmp_path, [filing(1, "HOT", f"{DAYS[-1]} 14:00", "Press Release", "later")])
    write_bars(tmp_path)
    assert desk.run(store, "trainer", {"symbol": "HOT"})["widget"]["news"] == [["14:00", "Press Release"]]
    web = Path(__file__).resolve().parents[1] / "nifty_analyser" / "web"
    assert "w.news.filter(([t]) => t <= at)" in (web / "desk.js").read_text()          # nothing later than the bar shown
    assert all(f'"{key}"' in (web / "system.js").read_text() for key in ("desk.most", "desk.mute", "deskReminders"))
    assert "nonews" not in desk.CARDS


def test_one_bad_window_among_several_needs_a_stricter_range(tmp_path):
    out = desk.run(site(tmp_path), "mytrades", {"book": book(DAYS[-3:])})
    assert not any("skip" in n for n in out["notes"])


def test_execution_restates_a_fill_from_before_a_split(tmp_path):
    store = site(tmp_path)
    write_bars(tmp_path)
    (store.raw / "corporate_actions.json").write_text('[{"symbol": "HOT", "exDate": "01-Jan-2099", "subject": "Bonus 1:1"}]')
    out = desk.run(store, "execution", {"book": HEAD + f"HOT,{DAYS[-1]},buy,10,202,{DAYS[-1]}T09:20:00"})
    assert out["tiles"][0][1] == "+100.0 bps" and "restated" in out["notes"][-1]


def test_execution_follows_a_rename_and_names_what_it_leaves_out(tmp_path):
    store = site(tmp_path)                                   # B-321: these trades were skipped without a word
    write_bars(tmp_path)
    (tmp_path / "raw" / "symbol_changes.csv").write_text("SYMBOL,OLD SYMBOL,NEW SYMBOL,EFFECTIVE DATE\nx,OLDHOT,HOT,01-JAN-2099\n")
    lines = [f"OLDHOT,{DAYS[-1]},buy,10,101,{DAYS[-1]}T09:20:00", f"NOBARS,{DAYS[-1]},buy,1,10,{DAYS[-1]}T09:20:00"]
    out = desk.run(store, "execution", {"book": HEAD + "\n".join(lines)})
    assert out["tiles"][0][1] == "+100.0 bps"
    assert out["notes"][-1] == f"Left out, no stored bars for that stock and day (1): NOBARS {DAYS[-1]}."
