"""Records check (F-034): names the ledger that fails and says how old the backup is; writes nothing."""
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.web import WebData

from test_web import site  # noqa: F401  (fixture)


def test_broken_ledger_is_named_and_nothing_is_written(site, tmp_path):  # noqa: F811
    ctx, client = site
    for name in ("vol_ledger.jsonl", "range_ledger.jsonl"):
        AuditLog(tmp_path / name).append("x", {"a": 1})
    path = tmp_path / "range_ledger.jsonl"
    path.write_text(path.read_text().replace('"a":1', '"a":2'))
    before = sorted(p.name for p in tmp_path.iterdir())
    out = client.get("/api/records/check").json()
    assert [(x["name"], x["ok"], x["first_bad_entry"]) for x in out["ledgers"]] == [("range_ledger.jsonl", False, 1), ("vol_ledger.jsonl", True, None)]
    assert out["backup"] == {"set": False, "newest_days": None, "reachable": False} and sorted(p.name for p in tmp_path.iterdir()) == before
    target = tmp_path / "usb"
    (target / "nifty-ledgers-x").mkdir(parents=True)
    (tmp_path / "backup_dir.txt").write_text(str(target))
    assert WebData(ctx, tmp_path, tmp_path, tmp_path).records_check()["backup"]["newest_days"] == 0
