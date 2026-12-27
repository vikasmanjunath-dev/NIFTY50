"""Debug pass: a short factual sentence is still checked against the evidence; filing times stored in another unit give the same feature."""
from types import SimpleNamespace

import numpy as np
import pandas as pd

from nifty_analyser.documents import nli
from nifty_analyser.features.volatility import _days_since_results


def test_short_claim_is_checked(monkeypatch):
    monkeypatch.setattr(nli, "entailment_probs", lambda premise, claims: np.array([[0.0, 0.0, 1.0]] * len(claims)))
    item = SimpleNamespace(publication_time="2026-01-01", claim_span="Profit rose 4%", category="Results")
    out = nli.nli_check("Profit fell. [1]", SimpleNamespace(is_empty=False, evidence_items=[item]))
    assert out["n_claims"] == 1 and not out["passed"]
    assert nli.split_claims("Yes.") == []


def test_days_since_results_does_not_depend_on_the_time_unit():
    when = pd.Series(pd.to_datetime(["2026-01-11"]).tz_localize("Asia/Kolkata"))
    frame = pd.DataFrame({"instrument_id": ["NSE:TCS"], "available_time": when.dt.as_unit("ns")})
    filings = pd.DataFrame({"instrument_id": ["NSE:TCS"], "category": ["Financial Results"],
                            "available_time": pd.to_datetime(["2026-01-01"]).tz_localize("Asia/Kolkata").as_unit("us")})
    assert _days_since_results(frame, filings).iloc[0] == 10
