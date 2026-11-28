import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from export_static import public_system


def test_hosted_snapshot_omits_owner_activity():
    out = public_system({"recent": [{"kind": "refresh", "time": "t"}], "audit_entries": 9, "audit_ok": True, "runs": [{"started": "t"}]})
    assert out == {"recent": [], "audit_entries": 0, "audit_ok": True, "runs": []}


def test_ledger_anchor_matches_the_tail_and_exposes_only_hashes(tmp_path):
    from export_static import ledger_anchor

    from nifty_analyser.ops.audit import AuditLog

    log = AuditLog(tmp_path / "vol_ledger.jsonl")
    log.append("vol_forecast", {"secret": 1})
    last = log.append("vol_forecast", {"secret": 2})
    (tmp_path / "paper_ledger.jsonl").write_text("")
    assert ledger_anchor(tmp_path) == {"vol_ledger": {"seq": 2, "hash": last["hash"], "chain_ok": True}}
