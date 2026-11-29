import numpy as np
import pandas as pd

from nifty_analyser.features.day_range import FEATURES, range_frame


def bars(n=400, seed=0):
    rng = np.random.default_rng(seed)
    t = pd.date_range("2022-01-03", periods=n, freq="B", tz="Asia/Kolkata")
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    open_ = close * np.exp(rng.normal(0, 0.003, n))
    return pd.DataFrame({"instrument_id": "NSE:AAA", "event_time": t, "open": open_, "close": close,
                         "high": np.maximum(open_, close) * (1 + rng.uniform(0, 0.01, n)), "low": np.minimum(open_, close) * (1 - rng.uniform(0, 0.01, n))})


def test_target_is_the_next_session_and_inputs_do_not_look_ahead():
    b = bars()
    full = range_frame(b)
    assert full.next_range.iloc[100] == np.log(b.high.iloc[101] / b.low.iloc[101])
    known = ["base_prev", "base_atr", "base_ewma", *FEATURES]
    part = range_frame(b.iloc[:300])
    pd.testing.assert_frame_equal(full.iloc[:300][known].reset_index(drop=True), part[known].reset_index(drop=True))
    assert np.isnan(part.next_range.iloc[-1])
