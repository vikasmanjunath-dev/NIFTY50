"""B-315, B-316: a board-meeting request that fails must not erase stored dates, or be recorded as a company with none."""
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backfill_board_meetings as fifty
import backfill_meetings500 as rest
from nifty_analyser.documents import ingest

RECORD = {"bm_date": "05-Jan-2027", "bm_timestamp": "20-Dec-2026 10:00:00", "bm_purpose": "Financial Results"}


def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise OSError("refused")
    monkeypatch.setattr(ingest.urllib.request, "urlopen", refuse)
    monkeypatch.setattr(ingest.time, "sleep", lambda s: None)


def test_a_failed_company_keeps_its_stored_meetings(tmp_path, monkeypatch):
    ids = fifty.ingestible_instrument_ids()
    broken = fifty.get_instrument(ids[0])
    old = fifty.normalise([RECORD], ids[0])
