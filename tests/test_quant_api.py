"""Routes answer from the built file, refuse bad input without a server error, and take holdings only in the body (T-232)."""
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from nifty_analyser.ops.quant_api import attach_quant
from tests.test_quant_mix import VALUES, VOLS


def client(tmp_path, built=True):
    if built:
        (tmp_path / "quant.json").write_text(json.dumps(VALUES))
        (tmp_path / "volatility_latest.json").write_text(json.dumps({"5": VOLS}))
    return TestClient(attach_quant(FastAPI(), tmp_path), raise_server_exceptions=False)


def test_routes(tmp_path):
    c = client(tmp_path)
    assert c.get("/api/quant/stock/A").json()["sector"] == "IT" and c.get("/api/quant/stock/Q").status_code == 404
    assert c.get("/api/quant/measures").json()["measures"][0]["does_not_say"]
    assert c.post("/api/quant/mix", json={"holdings": {"A": 10}}).json()["used"] == ["A"]
    assert c.get("/api/quant/mix").status_code == 405


def test_bad_input_and_missing_files_are_not_server_errors(tmp_path):
    c = client(tmp_path)
    for body in ({}, {"holdings": {}}, {"holdings": {"A": -1}}, {"holdings": {"A": "x"}}, {"holdings": [1]}, {"holdings": {str(i): 1 for i in range(101)}}):
        assert c.post("/api/quant/mix", json=body).status_code in (400, 422), body
    for raw in (b"not json", b'{"holdings": {"A": NaN}}', b'{"holdings": {"A": 1e999}}'):
        assert c.post("/api/quant/mix", content=raw, headers={"content-type": "application/json"}).status_code in (400, 422), raw
    assert client(tmp_path / "empty", built=False).get("/api/quant/stock/A").status_code == 503
