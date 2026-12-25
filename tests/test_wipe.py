"""The wipe removes the journal and its backup copies, and nothing else (T-298)."""
from types import SimpleNamespace

from fastapi.testclient import TestClient

from nifty_analyser.ops import wipe as w


def layout(tmp_path):
    processed, backups = tmp_path / "processed", tmp_path / "backups"
    for folder in (processed, backups / "nifty-ledgers-1", backups / "nifty-ledgers-2"):
        folder.mkdir(parents=True)
        for name in ("journal_ledger.jsonl", "vol_ledger.jsonl"):
            (folder / name).write_text("{}\n")
    (processed / "backup_dir.txt").write_text(str(backups))
    return processed, backups


def test_journal_and_its_copies_go_and_forecast_records_stay(tmp_path):
    processed, backups = layout(tmp_path)
    assert w.wipe(processed) == {"removed": 3, "failed": [], "backup_unreachable": False}
    assert not list(tmp_path.rglob("journal_ledger.jsonl")) and len(list(tmp_path.rglob("vol_ledger.jsonl"))) == 3
    assert w.wipe(processed)["removed"] == 0


def test_a_missing_backup_folder_is_reported(tmp_path):
    processed, _ = layout(tmp_path)
    (processed / "backup_dir.txt").write_text(str(tmp_path / "unplugged"))
    assert w.wipe(processed) == {"removed": 1, "failed": [], "backup_unreachable": True}


def test_only_the_app_itself_can_ask(tmp_path):
    from fastapi import FastAPI

    from nifty_analyser.ops.web import attach_web
    processed, _ = layout(tmp_path)
    app = attach_web(FastAPI(), SimpleNamespace(), SimpleNamespace(processed=processed, **dict.fromkeys(
        ("review", "calendar", "overview", "stock", "filings", "categories", "portfolio", "model", "system", "backup", "record", "preopen", "sector", "compare", "ask_status"), lambda: {})))
    client = TestClient(app, base_url="http://127.0.0.1")
    assert client.post("/api/wipe").status_code == 403
    assert client.post("/api/wipe", headers={"X-Requested-With": "nifty-web", "Origin": "http://evil.example"}).status_code == 403
    assert (processed / "journal_ledger.jsonl").exists()
    assert client.post("/api/wipe", headers={"X-Requested-With": "nifty-web"}).json()["removed"] == 3


def _review_setup(tmp_path):
    source, target = tmp_path / "p", tmp_path / "t"
    source.mkdir()
    (source / "journal_ledger.jsonl").write_text("")
    (source / "backup_dir.txt").write_text(str(target))
    return source, target


def test_wipe_retry_still_removes_an_encrypted_copy_that_failed(tmp_path, monkeypatch):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
    import backup_ledgers
    from nifty_analyser.ops import wipe
    source, target = _review_setup(tmp_path)
    out = backup_ledgers.encrypt_into(source, target, "x" * 12, "20260101-000000")
    real = Path.unlink

    def unlink(path, *a, **k):
        if path == out.resolve() or path.name == out.name:
            raise OSError("busy")
        real(path, *a, **k)

    monkeypatch.setattr(Path, "unlink", unlink)
    assert wipe.wipe(source)["failed"]
    monkeypatch.setattr(Path, "unlink", real)
    assert wipe.wipe(source)["removed"] == 1 and not out.exists()
    assert not (source / wipe.UNFINISHED).exists()
