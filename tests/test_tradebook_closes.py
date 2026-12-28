"""F-406: the latest stored close of each symbol still held."""
import pandas as pd

from appsource import WEB
from nifty_analyser.ops import holdings
from nifty_analyser.ops.tradebook import latest_closes


def test_latest_close_per_symbol(tmp_path):
    path = tmp_path / "bars500.parquet"
