import pandas as pd

from nifty_analyser.data import intraday_tags as t


def _lists(tmp_path):
    day = tmp_path / "2026-12-15"
    day.mkdir(parents=True)
    for name, syms in (("nifty100", ["AAA", "BBB", "CCC"]), ("niftymidcap150", ["DDD", "EEE"]), ("niftysmallcap250", ["FFF"])):
        pd.DataFrame({"Symbol": syms, "Industry": "X", "ISIN Code": [f"INE{s}" for s in syms]}).to_csv(day / f"{name}.csv", index=False)
    return tmp_path


def _bars():
    rows = [(s, pd.Timestamp("2026-12-15") + pd.Timedelta(days=d), v) for s, v in zip("AAA BBB CCC DDD EEE FFF".split(), (600, 500, 400, 300, 200, 100)) for d in range(3)]
    return pd.DataFrame(rows, columns=["symbol", "event_time", "turnover_lacs"])


def test_groups_split_the_large_segment_by_nifty_50_membership(tmp_path):
    out = t.tags(_lists(tmp_path), _bars(), {"AAA", "BBB"})
    assert out.set_index("symbol").group.to_dict() == {"AAA": "nifty50", "BBB": "nifty50", "CCC": "nifty100_ex50", "DDD": "midcap150", "EEE": "midcap150", "FFF": "smallcap250"}
    assert t.counts(out)["segments"] == {"large": 3, "mid": 2, "small": 1}


def test_liquidity_terciles_follow_traded_value(tmp_path):
    out = t.tags(_lists(tmp_path), _bars(), set()).set_index("symbol")
    assert out.liquidity.to_dict() == {"AAA": "high", "BBB": "high", "CCC": "mid", "DDD": "mid", "EEE": "low", "FFF": "low"}


def test_names_without_bars_are_listed(tmp_path):
    out = t.tags(_lists(tmp_path), _bars(), set())
    c = t.counts(out, present={"AAA", "BBB", "CCC", "DDD", "EEE"})
    assert c["with_bars"] == 5 and c["without_bars"] == ["FFF"]
