"""The 500-name figures: name order, sorting with gaps last, paging and CSV (T-304)."""
import json

from fastapi import FastAPI
from fastapi.testclient import TestClient

from nifty_analyser.ops.quant_api import attach_quant
from nifty_analyser.ops.web import WEB_DIR


def stock(segment, loss, flags=()):
    out = {"segment": segment, "facts": {"vol_66d": {"value": 0.2}}, "limits": {"flags": list(flags)}}
    return out | ({"var95_1d": {"loss": loss}} if loss is not None else {})


def client(tmp_path, extra=0):
    stocks = {"BBB": stock("mid", 0.05), "AAA": stock("small", 0.02, ["thinly traded"]), "CCC": stock("large", None), "=X": stock("small", 0.03)}
    stocks |= {f"Z{i:03d}": stock("large", 0.01) for i in range(extra)}
    (tmp_path / "quant500.json").write_text(json.dumps({"as_of": "2030-01-08", "basis": "price return", "stocks": stocks}))
    return TestClient(attach_quant(FastAPI(), tmp_path))


def names(c, **params):
    return [r["symbol"] for r in c.get("/api/quant/500", params=params).json()["rows"]]


def test_name_order_and_sorting_keeps_missing_last(tmp_path):
    c = client(tmp_path)
    assert names(c) == ["=X", "AAA", "BBB", "CCC"]
    assert names(c, sort="var95_1d") == ["AAA", "=X", "BBB", "CCC"] and names(c, sort="var95_1d", down=True) == ["BBB", "=X", "AAA", "CCC"]
    assert names(c, segment="small") == ["=X", "AAA"]
    assert c.get("/api/quant/500", params={"sort": "pe"}).status_code == 400 and c.get("/api/quant/500", params={"segment": "x"}).status_code == 400


def test_pages_of_fifty(tmp_path):
    c = client(tmp_path, extra=60)
    first, second = (c.get("/api/quant/500", params={"page": n}).json() for n in (0, 1))
    assert (first["total"], len(first["rows"]), len(second["rows"])) == (64, 50, 14)


def test_csv_has_every_row_and_cannot_start_a_formula(tmp_path):
    text = client(tmp_path, extra=60).get("/api/quant/500.csv", params={"sort": "var95_1d", "down": True}).text.splitlines()
    assert text[0].startswith("stock,size,var95_1d") and len(text) == 65 and any(line.startswith("'=X,") for line in text) and "thinly traded" in "".join(text)


def test_one_stock_and_an_unknown_one(tmp_path):
    c = client(tmp_path)
    assert c.get("/api/quant/500/aaa").json()["limits"]["flags"] == ["thinly traded"] and c.get("/api/quant/500/NOPE").status_code == 404


def test_the_500_pages_show_the_panels():
    page = (WEB_DIR / "market500.js").read_text()
    assert "quant500Screen()" in page and "quant500Stock(d.symbol)" in page
