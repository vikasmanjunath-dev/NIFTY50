"""Facts match hand-worked answers, hide below minimum history, and never change when later rows are removed (T-223)."""
import numpy as np
import pandas as pd

from nifty_analyser.features.quant.facts import stock_facts
from nifty_analyser.features.quant.registry import MEASURES


def bars(closes, volumes=None):
    days = pd.bdate_range("2024-01-01", periods=len(closes), tz="Asia/Kolkata")
    return pd.DataFrame({"event_time": days, "close": closes, "volume": volumes if volumes is not None else 100.0})


def test_known_answers():
    closes = np.full(300, 100.0)
    closes[200] = 80.0          # one fall of 20% and back
    closes[-1] = 90.0
    f = stock_facts(bars(closes))
    assert np.isclose(f["worst_day"]["value"], -0.2) and f["worst_day"]["date"] == str(bars(closes).event_time[200].date())
    assert np.isclose(f["drawdown"]["value"], -0.1) and np.isclose(f["max_drawdown"]["value"], -0.2)
    assert np.isclose(f["return_1m"]["value"], -0.1) and np.isclose(f["from_low"]["value"], 0.125)
    assert np.isclose(f["traded_value"]["value"], 10000.0) and np.isclose(f["relative_volume"]["value"], 1.0)


def test_every_registered_measure_is_computed_and_short_history_is_hidden():
    long = stock_facts(bars(100 * np.exp(np.cumsum(np.random.default_rng(0).normal(0, 0.01, 400)))))
    assert set(long) == {m.key for m in MEASURES} and all(v["value"] is not None for v in long.values())
    short = stock_facts(bars(np.linspace(100, 110, 30)))
    assert short["return_1m"]["value"] is not None and short["return_3m"]["value"] is None and short["vol_20d"]["value"] is None


def test_removing_later_rows_changes_no_earlier_value():
    data = bars(100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.02, 600))))
    cut = data.iloc[:450]
    assert stock_facts(cut) == stock_facts(data[data.event_time <= cut.event_time.iloc[-1]])
    spiked = data.copy()
    spiked.loc[450:, "close"] *= 10
    assert stock_facts(spiked.iloc[:450]) == stock_facts(cut)


def test_blank_rows_are_ignored():
    data = bars(np.linspace(100, 200, 300))
    data.loc[299, "close"] = np.nan
    assert stock_facts(data)["vol_20d"]["as_of"] == str(data.event_time[298].date())
    assert stock_facts(data.iloc[:0]) == {}


def test_the_calmest_and_busiest_percentiles_never_count_today_against_itself():
    """A rolling and a direct standard deviation differ in the last digits, which used to count today as calmer than itself (B-106)."""
    rng = np.random.default_rng(3)
    moves = rng.normal(0, 0.02, 600)
    moves[-20:] = rng.normal(0, 0.0001, 20)                # the calmest 20 days of all
    assert stock_facts(bars(100 * np.exp(np.cumsum(moves))))["vol_percentile"]["value"] == 0.0
