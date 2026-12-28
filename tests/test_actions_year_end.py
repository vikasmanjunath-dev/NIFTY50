"""B-305: in late December the corporate-action fetch also asks for next year's announced ex-dates."""
import pandas as pd

from scripts import fetch_corporate_actions as fca


def _fetch(monkeypatch, tmp_path, answer):
    asked = []

    class Opener:
        def open(self, request, timeout):
            asked.append(request.full_url)
            return type("R", (), {"read": lambda _: answer(request.full_url)})()

    monkeypatch.setattr(fca.urllib.request, "build_opener", lambda *_: Opener())
    monkeypatch.setattr(fca.time, "sleep", lambda _: None)
    monkeypatch.setattr(fca, "DATA_RAW_DIR", tmp_path)
    real = pd.Timestamp
    monkeypatch.setattr(fca.pd, "Timestamp", type("T", (real,), {"now": classmethod(lambda cls, tz=None: real("2026-12-27 12:00", tz=tz))}))
    fca.main()
    return asked


def test_december_fetch_reaches_into_next_year(monkeypatch, tmp_path):
    asked = _fetch(monkeypatch, tmp_path, lambda url: b'[{"symbol": "ABC"}]')
    assert any(u.endswith("from_date=01-01-2027&to_date=25-02-2027") for u in asked)


def test_nothing_announced_for_next_year_yet_keeps_the_fetch(monkeypatch, tmp_path):
    _fetch(monkeypatch, tmp_path, lambda url: b"[]" if "01-01-2027" in url else b'[{"symbol": "ABC"}]')
    assert (tmp_path / "corporate_actions.json").exists()


def test_an_empty_past_year_still_keeps_the_old_file(monkeypatch, tmp_path):
    import pytest
    with pytest.raises(SystemExit):
        _fetch(monkeypatch, tmp_path, lambda url: b"[]" if "01-01-2023" in url else b'[{"symbol": "ABC"}]')
    assert not (tmp_path / "corporate_actions.json").exists()
