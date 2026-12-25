"""Only changes above the stated thresholds are listed (T-280)."""
from fastapi import FastAPI
from fastapi.testclient import TestClient

from nifty_analyser.ops import changes as c


def stock(total, yearly=0.2):
    return {"today": {"total": total}, "facts": {"vol_20d": {"value": yearly}}}


def entry(date, vols, horizon=5):
    return {"kind": "vol_forecast", "payload": {"date": date, "horizon_days": horizon,
                                                  "forecasts": [{"instrument_id": i, "forecast_vol": v} for i, v in vols.items()]}}


VALUES = {"as_of": "2030-01-08", "stocks": {"NSE:A": stock(0.04), "NSE:B": stock(0.01), "NSE:C": stock(-0.001)}}
LEDGER = [entry("2030-01-07", {"NSE:A": 0.20, "NSE:B": 0.20, "NSE:C": 0.20}), entry("2030-01-08", {"NSE:A": 0.21, "NSE:B": 0.26, "NSE:C": 0.20}),
          entry("2030-01-08", {"NSE:C": 0.9}, horizon=20)]


def test_only_what_passes_a_threshold_is_listed():
    out = c.changes({"NSE:A": 1000.0, "NSE:B": 1000.0, "NSE:C": 1000.0}, VALUES, LEDGER)
    assert [(x["kind"], x["id"]) for x in out["items"]] == [("move", "NSE:A"), ("forecast", "NSE:B")]
    assert out["compared_with"] == "2030-01-07" and out["covers"] == 1.0


def test_a_large_day_for_the_whole_mix_leads():
    out = c.changes({"NSE:A": 1000.0, "NSE:GONE": 1000.0}, VALUES, LEDGER)
    assert out["items"][0]["kind"] == "mix" and out["items"][0]["rupees"] == 40.0 and out["covers"] == 0.5


def test_a_quiet_day_and_a_missing_earlier_forecast_give_nothing():
    assert c.changes({"NSE:C": 1000.0}, VALUES, LEDGER)["items"] == []
    alone = c.changes({"NSE:B": 1000.0}, VALUES, LEDGER[1:])
    assert alone["compared_with"] is None and alone["items"] == []


def test_the_route_checks_its_input(tmp_path):
    import json

    from nifty_analyser.ops.quant_api import attach_quant
    (tmp_path / "quant.json").write_text(json.dumps(VALUES))
    client = TestClient(attach_quant(FastAPI(), tmp_path))
    assert client.post("/api/quant/changes", json={"holdings": {"NSE:A": 1000}}).json()["items"][0]["kind"] == "mix"
    assert client.post("/api/quant/changes", json={"holdings": {"NSE:A": -1}}).status_code == 400
