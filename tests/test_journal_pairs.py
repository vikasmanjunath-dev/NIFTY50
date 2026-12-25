import pytest

from nifty_analyser.features import journal_pairs as jp

CSV = """symbol,trade_date,trade_type,quantity,price,order_execution_time
abc,2026-12-17,buy,100,100.0,2026-12-17T09:30:00
ABC,2026-12-17,sell,60,101.0,2026-12-17T10:00:00
ABC,2026-12-17,sell,40,99.0,2026-12-17T10:30:00
XYZ,2026-12-17,sell,10,200.0,2026-12-17T11:00:00
XYZ,2026-12-17,buy,10,198.0,2026-12-17T11:20:00
LMN,2026-12-17,buy,5,50.0,2026-12-17T12:00:00
"""


def test_fifo_pairs_partial_exits_shorts_and_leftovers():
    trips, left = jp.pair(jp.parse(CSV))
    abc = trips[trips.symbol == "ABC"].sort_values("exit_time")
    assert abc.qty.tolist() == [60, 40] and abc.gross.tolist() == [60.0, -40.0] and abc.hold_min.tolist() == [30.0, 60.0]
    xyz = trips[trips.symbol == "XYZ"].iloc[0]
    assert xyz.side == "short" and xyz.gross == 20.0 and xyz.net < xyz.gross and xyz.charges > 0
    assert left.to_dict("records") == [{"symbol": "LMN", "day": "2026-12-17", "open_qty": 5}]


@pytest.mark.parametrize("bad", ["a,b\n1,2\n", CSV.replace("buy,100", "hold,100", 1), CSV.replace("100.0,2026", "-1,2026", 1)])
def test_bad_files_are_rejected_with_a_reason(bad):
    with pytest.raises(ValueError):
        jp.parse(bad)


def test_hand_checked_totals_for_three_round_trips():
    # ABC long 100@100 -> 60@101 + 40@99: gross +60 and -40; XYZ short 10@200 -> 198: gross +20. Charges are the dated table's, so net = gross - charges.
    trips, _ = jp.pair(jp.parse(CSV))
    assert round(trips.gross.sum(), 2) == 40.0 and len(trips) == 3
    assert round(trips.net.sum(), 2) == round(40.0 - trips.charges.sum(), 2) and 0 < trips.charges.sum() < 40


def test_the_journal_makes_no_network_call():
    from pathlib import Path
    for name in ("journal_pairs.py", "journal_summary.py"):
        src = (Path(__file__).resolve().parents[1] / "nifty_analyser" / "features" / name).read_text()
        assert not any(w in src for w in ("requests", "urllib", "http.client", "socket", "yfinance", "httpx", "fetch("))


HEAD = "symbol,trade_date,trade_type,quantity,price\n"


def test_excel_bom_indian_dates_suffix_and_thousands_separator():
    f = jp.parse("\ufeff" + HEAD + 'tcs-EQ,05-12-2026,buy,1,"4,100.50"\nBAJAJ-AUTO,2026-12-05,buy,1,9000\n')
    assert f.day.tolist() == ["2026-12-05", "2026-12-05"] and sorted(f.symbol) == ["BAJAJ-AUTO", "TCS"] and f.price.max() == 9000 and 4100.5 in f.price.values


@pytest.mark.parametrize("row", ["A,2026-12-17,buy,1.5,100", "A,2026-12-17,buy,inf,100", "A,2026-12-17,buy,1,inf", ",2026-12-17,buy,1,100",
                                 "A,not-a-date,buy,1,100"])
def test_more_bad_rows_are_rejected(row):
    with pytest.raises(ValueError):
        jp.parse(HEAD + row + "\n")


def test_no_time_column_gives_unknown_times_not_midnight_and_keeps_file_order():
    trips, _ = jp.pair(jp.parse(HEAD + "A,2026-12-17,buy,1,100\nA,2026-12-17,sell,1,101\n"))
    assert trips.entry_time.isna().all() and trips.hold_min.isna().all() and trips.side.tolist() == ["long"]


def test_clock_only_and_offset_times_become_india_time_on_the_trade_date():
    head = HEAD.strip() + ",order_execution_time\n"
    f = jp.parse(head + "A,2026-12-17,buy,1,100,09:30:00\nA,2026-12-17,sell,1,101,2026-12-17T04:30:00+00:00\n")
    assert [t.strftime("%Y-%m-%d %H:%M") for t in f.time] == ["2026-12-17 09:30", "2026-12-17 10:00"]


def test_repeated_trade_ids_count_once_and_one_order_pays_one_cap():
    head = HEAD.strip() + ",trade_id,order_id\n"
    rows = "A,2026-12-17,buy,100,1000,1,B1\nA,2026-12-17,buy,100,1000,2,B1\nA,2026-12-17,sell,200,1000,3,S1\n"
    f = jp.parse(head + rows + rows)
    trips, left = jp.pair(f)
    assert len(f) == 3 and left.empty and len(trips) == 2
    from nifty_analyser.features.intraday_costs import charges
    assert abs(trips.charges.sum() - charges(200000, 200000)["total"]) <= 0.05      # paisa rounding per piece


def test_selling_more_than_is_open_leaves_a_short_and_no_trips_keeps_the_columns():
    trips, left = jp.pair(jp.parse(HEAD + "A,2026-12-17,buy,5,100\nA,2026-12-17,sell,8,101\n"))
    assert trips.qty.tolist() == [5] and left.open_qty.tolist() == [-3]
    none, _ = jp.pair(jp.parse(HEAD + "A,2026-12-17,buy,5,100\n"))
    assert none.empty and list(none.columns) == jp.TRIP_COLS


def test_old_trades_are_flagged_as_using_assumed_rates():
    old, _ = jp.pair(jp.parse(HEAD + "A,2024-01-02,buy,1,100\nA,2024-01-02,sell,1,101\n"))
    new, _ = jp.pair(jp.parse(HEAD + "A,2027-01-04,buy,1,100\nA,2027-01-04,sell,1,101\n"))
    assert old.rates_assumed.all() and not new.rates_assumed.any()
