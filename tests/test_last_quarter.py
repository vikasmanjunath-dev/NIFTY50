"""B-127: an older quarter is never presented as "the last quarter"."""
import pandas as pd

from nifty_analyser.documents.index import VectorIndex
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.evidence_service import DocsContext, EvidenceRequest, explain, newest_results_filing
from tests.test_evidence_service import TZ, Emb

NOW = pd.Timestamp("2026-06-01 12:00", tz=TZ)


def _ctx(tmp_path, periods, reply):
    d = pd.DataFrame({"doc_id": [f"d{i}" for i in range(len(periods))], "text": [f"Company submitted the financial results for the period ended {p}." for p in periods],
                      "available_time": [pd.Timestamp(p, tz=TZ) + pd.Timedelta(days=30) for p in periods], "instrument_id": "NSE:RELIANCE",
                      "category": "Financial Result Updates", "source_id": "s"})
    ix = VectorIndex(tmp_path / "ix", Emb()); ix.add(d)
    return DocsContext(d, ix, AuditLog(tmp_path / "a.jsonl"), None, now=lambda: NOW, generate=lambda q, p: reply(p))


def _ask(ctx):
    return explain(EvidenceRequest(query="What were the results in the last quarter?", instrument_id="NSE:RELIANCE", top_k=1), ctx)



def test_newest_filing_is_put_in_the_evidence_and_may_be_cited(tmp_path):
    ctx = _ctx(tmp_path, ["December 31, 2025", "March 31, 2026"], lambda p: "The company submitted the financial results for the period ended March 31, 2026 [1].")
    r = _ask(ctx)
    assert r.evidence.pack["evidence_items"][0]["doc_id"] == "d1" and r.status == "OK", r.warnings


def test_stale_store_is_not_called_the_last_quarter(tmp_path):
    r = _ask(_ctx(tmp_path, ["June 30, 2025"], lambda p: "The company submitted the financial results for the period ended June 30, 2025 [1]."))
    assert r.status == "BLOCKED" and r.answer is None and "older than the last quarter" in r.warnings[-1]


def test_newest_is_by_period_not_by_filing_order(tmp_path):
    ctx = _ctx(tmp_path, ["March 31, 2026", "December 31, 2025"], lambda p: "")
    ctx.documents.loc[1, "available_time"] = NOW
    assert newest_results_filing(ctx.documents, "NSE:RELIANCE", NOW)[1] == pd.Timestamp("2026-03-31")


def test_digest_fallback_is_held_to_the_same_rule(tmp_path, monkeypatch):
    monkeypatch.setattr("nifty_analyser.ops.evidence_service.best_rerank", lambda pack: 9.0)
    r = _ask(_ctx(tmp_path, ["June 30, 2025"], lambda p: "Insufficient evidence to answer."))
    assert r.answer_source is None and r.status == "ABSTAIN" and "older than the last quarter" in r.warnings[-1]
    fresh = _ask(_ctx(tmp_path / "b", ["March 31, 2026"], lambda p: "Insufficient evidence to answer."))
    assert fresh.status == "OK" and fresh.answer_source == "digest", fresh.warnings
