"""F-318: junk in any POST gets a 4xx or a normal answer, never a 500. Every POST route of the app is listed by the app itself."""
import json

import pytest
from fastapi.testclient import TestClient

from nifty_analyser.desk.core import CARDS, Store
from nifty_analyser.ops.desk_api import attach_desk
from nifty_analyser.ops.quant_api import attach_quant
from tests.test_web import site  # noqa: F401  (fixture)

LONG = "x" * 100_000
VALUES = [None, "", "-1", -1, 0, 1e308, -1e308, LONG, [], {}, [None], {"NSE:INFY": -1}, {"NSE:INFY": 1e308}, [1e308], True, "1e308", "\u0000", "[" * 2000]
KEYS = ["holdings", "changes", "text", "rules", "decision", "expectation", "sessions", "chance", "number", "came_true", "premise", "question", "instrument_id", "symbol", "amount", "book", "reason"]
RAW = [b"", b"null", b"[]", b"1e308", b'"a"', b"{", b'{"a": NaN}', b'{"holdings": {"NSE:INFY": Infinity}}', b"[" * 100_000, b"\xff\xfe"]
HEADERS = {"x-requested-with": "nifty-web", "content-type": "application/json"}


def bodies():
    yield from RAW
    for value in VALUES:
        yield json.dumps({k: value for k in KEYS}).encode()


@pytest.fixture
def client(site, tmp_path):  # noqa: F811
    ctx, first = site
    app = attach_quant(first.app, tmp_path, ctx=ctx)
    attach_desk(app, Store(tmp_path, ctx.now_fn))
    return TestClient(app, base_url="http://127.0.0.1", raise_server_exceptions=False)


def test_no_post_route_answers_500_to_junk(client):
    paths = sorted({r.path for r in client.app.routes if "POST" in getattr(r, "methods", ())})
    assert len(paths) >= 14
    urls = []
    for p in paths:
        if p == "/api/desk/{key}":
            urls += [f"/api/desk/{k}" for k in CARDS]
        else:
            urls.append(p.replace("{seq}", "1"))
    bad = []
    for url in urls:
        for body in bodies():
            r = client.post(url, content=body, headers=HEADERS)
            if r.status_code >= 500 and r.status_code != 503:
                bad.append((url, r.status_code, body[:80]))
                break
    assert bad == []


def test_usual_trading_with_no_holdings_and_stored_bars(tmp_path):
    import pandas as pd

    from nifty_analyser.ops.market500 import Market500

    pd.DataFrame({"symbol": ["AAA"], "event_time": pd.to_datetime(["2026-01-01"]), "turnover_lacs": [1.0]}).to_parquet(tmp_path / "bars500.parquet")
    market = Market500.__new__(Market500)
    market.processed = tmp_path
    assert market.usual_trading({}) == {"rows": []}
