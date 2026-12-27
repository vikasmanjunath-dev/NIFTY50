"""Debug pass: absurd trade-book figures, a date with a trailing newline and a damaged replay file are answered, not crashed on."""
import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from nifty_analyser.ops import tradebook
from nifty_analyser.ops.intraday_api import Intraday500
from nifty_analyser.ops.market500 import Market500
from nifty_analyser.ops.web import WEB_DIR, WebData, attach_web

HEAD = "symbol,trade_date,trade_type,quantity,price\n"


@pytest.mark.parametrize("row", ["TCS,2026-01-01,buy,1e308,100", "TCS,2026-01-01,buy,1,1e308", "TCS,2026-01-01,buy,1e30,1"])
def test_trade_book_refuses_figures_that_would_overflow(row):
    with pytest.raises(ValueError, match="too large"):
        tradebook.report(HEAD + row)


def _status(call):
    with pytest.raises(HTTPException) as e:
        call()
    return e.value.status_code


def test_day_with_a_trailing_newline_is_refused(tmp_path):
    assert _status(lambda: Intraday500(tmp_path, tmp_path).replay_ends("2026-12-24\n")) == 400


def test_damaged_replay_file_is_reported(tmp_path):
    api = Intraday500(tmp_path, tmp_path)
    api.replay_dir.mkdir()
    (api.replay_dir / "2026-12-24.parquet").write_bytes(b"PAR1 half a file")
    assert _status(lambda: api.replay_ends("2026-12-24")) == 503
    assert _status(lambda: api.replay_frame("2026-12-24", "10:30", 0, 50)) == 503


def test_stock_page_takes_a_bare_symbol():
    src = (WEB_DIR / "stock.js").read_text()
    assert "`NSE:${name.toUpperCase().replace(/^NSE:/, \"\")}`" in src


@pytest.mark.parametrize("body", ["TCS,2026-01-01,buy,1,100,\nTCS,2026-01-02,sell,1,101,\n", "TCS,2026-01-01,buy,1,100\nTCS,2026-01-02,sell,1,101\n,,,,\n"])
def test_trade_book_with_trailing_commas_or_blank_rows_is_read(body):
    out = tradebook.report(HEAD + body)
    assert out["fills"] == 2 and out["turnover"] == 201.0


def test_damaged_data_file_is_answered_with_what_to_run(tmp_path):
    (tmp_path / "m500_days.parquet").write_bytes(b"PAR1 half a file")
    app = FastAPI()
    attach_web(app, None, data=WebData(None, tmp_path, tmp_path, tmp_path), market500=Market500(tmp_path, tmp_path))
    r = TestClient(app, base_url="http://127.0.0.1").get("/api/m500/day")
    assert r.status_code == 503 and "daily_refresh" in r.json()["detail"]
