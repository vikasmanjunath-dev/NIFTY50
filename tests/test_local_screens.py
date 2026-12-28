"""The trade book and limit screens: local routes, safe refusals, and nothing of them in the public copy."""
import json
import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from appsource import WEB
from nifty_analyser.ops.web import WebData, attach_web

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
CSV = "symbol,trade_date,trade_type,quantity,price\nINFY,2026-12-01,buy,10,1000\nINFY,2026-12-02,sell,10,1100\n"
APP = {"X-Requested-With": "nifty-web"}


def client(tmp_path):
    return TestClient(attach_web(FastAPI(), None, WebData(None, processed=tmp_path, raw=tmp_path), hosts=["testserver"]))


def test_trade_book_report_and_refusal(tmp_path):
    c = client(tmp_path)
    assert c.post("/api/tradebook", json={"text": CSV}).json()["gross_realised"] == 1000
    bad = c.post("/api/tradebook", json={"text": "a,b\n1,2\n"})
    assert bad.status_code == 422 and "missing columns" in bad.json()["detail"]
    assert not list(tmp_path.iterdir())


def test_limits_are_saved_only_from_the_app_and_only_when_valid(tmp_path):
    (tmp_path / "quant.json").write_text(json.dumps({"stocks": {"NSE:TCS": {}}}))
    c, rule = client(tmp_path), {"id": " nse:tcs ", "measure": "vol_20d", "above": 0.35}
    assert c.post("/api/limits", json={"rules": [rule]}).status_code == 403
    for wrong in ({**rule, "measure": "price"}, {**rule, "id": "NSE:NOPE"}):
        assert c.post("/api/limits", json={"rules": [wrong]}, headers=APP).status_code == 422
    assert c.post("/api/limits", json={"rules": [rule]}, headers=APP).status_code == 200
    assert c.get("/api/limits").json()["rules"] == [{**rule, "id": "NSE:TCS"}]
    (tmp_path / "thresholds.json").write_text("{")
    assert "cannot be read" in c.get("/api/limits").json()["problem"]


def test_public_copy_has_neither_screen(tmp_path):
    from export_static import APP_EDITS, LOCAL_PAGES, copy_web
    copy_web(tmp_path)
    assert not (tmp_path / "local.js").exists() and {"trades", "limits"} <= set(LOCAL_PAGES)
    system = (WEB / "system.js").read_text()
    for old, new in APP_EDITS:
        system = system.replace(old, new)
    assert "#/trades" not in system and "#/limits" not in system


def test_trade_book_takes_several_files_within_limits(tmp_path):
    c = client(tmp_path)
    buy, sell = CSV.split("\n")[0] + "\nINFY,2025-01-01,buy,10,1000\n", CSV.split("\n")[0] + "\nINFY,2026-01-05,sell,10,1100\n"
    assert c.post("/api/tradebook", json={"texts": [buy, sell]}).json()["gross_realised"] == 1000
    assert c.post("/api/tradebook", json={"texts": []}).status_code == 422 and c.post("/api/tradebook", json={}).status_code == 422
    assert c.post("/api/tradebook", json={"texts": [buy] * 21}).status_code == 413
