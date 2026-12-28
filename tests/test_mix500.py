"""F-604: the Portfolio page's whole-mix figures for holdings outside the Nifty 50, and the study behind them."""
import json

import numpy as np
import pandas as pd
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nifty_analyser.features.quant import mix500
from nifty_analyser.ops import quant_api
from nifty_analyser.ops.web import WEB_DIR
from scripts import run_mix500_study as study


def _bars(names=30, days=320, end=None, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range(end=end or pd.Timestamp.now().normalize(), periods=days, tz="Asia/Kolkata")
    move = rng.normal(0, 0.01, (days, 1)) + rng.normal(0, 0.012, (days, names))
    close = 100 * np.exp(move.cumsum(axis=0))
    return pd.DataFrame([{"symbol": f"S{j}", "event_time": d, "close": close[i, j], "suspect": False}
                         for i, d in enumerate(dates) for j in range(names)])


