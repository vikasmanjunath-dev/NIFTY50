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


def test_one_name_is_its_own_volatility_and_a_name_without_history_is_named():
    r = mix500.returns(_bars(3))
    out = mix500.mix_figures({"S0": 1000.0, "NEW": 500.0}, r, 1.1)
    assert out["used"] == ["S0"] and out["left_out"] == ["NEW"]
    assert np.isclose(out["typical_move"], mix500.volatility(r).S0.iloc[-1] * 1.1)
    assert np.isclose(out["loss_95_rupees"], 1.561 * out["typical_move"] * 1000)
    assert mix500.mix_figures({"NEW": 1.0}, r, 1.1) == {"used": [], "left_out": ["NEW"]}


def test_the_study_judges_past_only_and_both_conditions():
    r = mix500.returns(_bars(30, 700, end=pd.Timestamp("2025-12-15")))
    window = (str(r.index[-200].date()), str(r.index[-1].date()))
    out = study.judge_group(r, mixes=100, window=window, start=str(r.index[300].date()))
    assert out["dates"] == 195 and 0.8 < out["std_z"] < 1.2                # the last five dates have no outcome
    assert out["passes"] == (out["interval_90"][0] <= 0.05 <= out["interval_90"][1] and 0.9 <= out["std_z"] <= 1.1)


def test_route_answers_only_when_the_study_passed(tmp_path, monkeypatch):
    _bars(3).to_parquet(tmp_path / "bars500.parquet")
    report = tmp_path / "mix500.json"
    monkeypatch.setattr(quant_api, "MIX500_REPORT", report)
    client = TestClient(quant_api.attach_quant(FastAPI(), tmp_path), raise_server_exceptions=False)
    body = {"holdings": {"NSE:S0": 100, "NSE:S1": 50, "NSE:GONE": 5}}
    assert client.post("/api/quant/mix500", json=body).status_code == 404
    for show, status in ((False, 404), (True, 200)):
        report.write_text(json.dumps({"show": show, "groups": {"all": {"multiplier": 1.1, "breach_rate": 0.068}}}))
        assert client.post("/api/quant/mix500", json=body).status_code == status
    out = client.post("/api/quant/mix500", json=body).json()
    assert out["used"] == ["S0", "S1"] and out["left_out"] == ["GONE"] and out["breach_rate"] == 0.068


def test_the_page_asks_only_when_a_holding_is_outside_the_fifty():
    page = (WEB_DIR / "portfolio.js").read_text()
    assert "if (held.length < holdings.size) quantMix500([...holdings])" in page
    assert "not yet tested on held-back data" in (WEB_DIR / "quant.js").read_text()
