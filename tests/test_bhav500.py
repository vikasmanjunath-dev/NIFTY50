import pandas as pd

from nifty_analyser.data.bhav500 import done_dates, load, merge_year, parse

HEAD = "SYMBOL, SERIES, DATE1, PREV_CLOSE, OPEN_PRICE, HIGH_PRICE, LOW_PRICE, LAST_PRICE, CLOSE_PRICE, AVG_PRICE, TTL_TRD_QNTY, TURNOVER_LACS, NO_OF_TRADES, DELIV_QTY, DELIV_PER\n"
ROWS = ("AAA, EQ, 14-Dec-2026, 100, 101, 105, 99, 104, 104, 102, 1000, 1.02, 50, 600, 60\n"
        "BBB, BE, 14-Dec-2026, 10, 10, 10.5, 9.5, 10, 10, 10, 500, 0.05, 5, -, -\n"
        "BOND, GS, 14-Dec-2026, 100, 100, 100, 100, 100, 100, 100, 1, 0, 1, -, -\n"
        "BAD, EQ, 14-Dec-2026, 100, 0, 0, 0, 0, 0, 0, 0, 0, 0, -, -\n")
DAY = pd.Timestamp("2026-12-14")


def test_equity_series_are_kept_and_bad_rows_dropped():
    out = parse(HEAD + ROWS, DAY)
    assert list(out.symbol) == ["AAA", "BBB"] and out.delivery_pct.isna().tolist() == [False, True]
    assert str(out.available_time.iloc[0]) == "2026-12-14 21:00:00+05:30"


def test_a_file_for_another_date_is_ignored():
    assert parse(HEAD + ROWS, pd.Timestamp("2026-12-15")).empty


def test_storing_the_same_day_twice_adds_nothing(tmp_path):
    for _ in range(2):
        merge_year(tmp_path, parse(HEAD + ROWS, DAY))
    assert len(load(tmp_path)) == 2 and done_dates(tmp_path) == {"2026-12-14"}
