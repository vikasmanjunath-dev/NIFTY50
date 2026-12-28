"""F-406: the latest stored close of each symbol still held."""
import pandas as pd

from appsource import WEB
from nifty_analyser.ops import holdings
from nifty_analyser.ops.tradebook import latest_closes


def test_latest_close_per_symbol(tmp_path):
    path = tmp_path / "bars500.parquet"
    pd.DataFrame({"symbol": ["TCS", "TCS", "INFY"], "event_time": pd.to_datetime(["2026-01-02", "2026-01-01", "2026-01-01"]),
                  "close": [110.0, 100.0, 50.0]}).to_parquet(path)
    assert latest_closes(path, {"TCS", "NOPE"}) == {"TCS": 110.0}
    assert latest_closes(tmp_path / "absent.parquet", {"TCS"}) == {} and latest_closes(path, set()) == {}

