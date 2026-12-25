import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from nifty_analyser.features.quant.unusual import unusual

DAYS = pd.bdate_range("2028-01-03", periods=200, tz="Asia/Kolkata")


def rows(symbol, seed, days=DAYS, segment="small"):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"symbol": symbol, "event_time": days, "ret": rng.normal(0, 0.01, len(days)),
                         "volume": rng.integers(100, 1000, len(days)).astype(float), "suspect": False, "segment": segment})


def test_truncation_gives_the_same_answer_as_of_a_past_day():
    bars = pd.concat([rows("AAA", 1), rows("BBB", 2)], ignore_index=True)
    bars.loc[bars.event_time > DAYS[150], ["ret", "volume"]] = [0.5, 1e9]     # the future must not matter
    past = bars[bars.event_time <= DAYS[150]]
    pd.testing.assert_frame_equal(unusual(bars, as_of=DAYS[150].date()), unusual(past))


def test_percentiles_and_exclusions():
    big = rows("AAA", 1)
    big.loc[199, ["ret", "volume"]] = [-0.2, 5000.0]
    bad = rows("BAD", 3)
    bad.loc[180, "suspect"] = True          # only 18 clean sessions before today
    out = unusual(pd.concat([big, rows("BBB", 2), bad, rows("OUT", 4, segment=None), rows("OLD", 5, DAYS[:-1])], ignore_index=True))
    assert out.symbol.tolist() == ["AAA", "BBB"]
    a = out.iloc[0]
    assert a.move_pct == 1.0 and a.volume_pct == 1.0 and a.n == 199 and a.move_rank == 1.0


def test_the_500_build_stores_it_for_members():
    spec = importlib.util.spec_from_file_location("bq", Path(__file__).resolve().parents[1] / "scripts" / "build_quant.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    stocks = build.facts500(rows("AAA", 1).assign(close=100.0, sector="x"))["stocks"]
    assert stocks["AAA"]["unusual"]["n"] == 199 and 0 <= stocks["AAA"]["unusual"]["move_pct"] <= 1
