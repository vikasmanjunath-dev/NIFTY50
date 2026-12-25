"""A guessed type for filings NSE labels only "Updates" (T-286), from the existing classifier, which may decline.

Accuracy was rechecked on 2026 filings that have a clear exchange category: 99.4% when it answers, answering 94% of the
time, by the copy trained on filings up to May 2025. The vaguely labelled ones it is used on have no truth to score against."""
from __future__ import annotations

from pathlib import Path

from nifty_analyser.documents.event_classifier import MIN_CONTENT_CHARS, VAGUE, mask_text

NAMES = {"investor_meet": "investor meeting", "share_admin": "share certificates", "results_or_board_outcome": "results or board outcome",
         "press_release": "press release", "newspaper": "newspaper notice", "esop_allotment": "employee share grant", "trading_window": "trading window",
         "takeover_disclosure": "large-holding disclosure", "credit_rating": "credit rating", "dividend_record_date": "dividend or record date",
         "acquisition_mna": "acquisition or merger", "personnel": "people change", "shareholder_meeting": "shareholder meeting"}


def tag(items: list[dict], model) -> list[dict]:
    """Add `guess` to vaguely labelled items: a type name, or "not clear" when the classifier declines. Others are unchanged."""
    if model is None:
        return items
    ask = [(i, mask_text(x.get("text") or "", x.get("category"))) for i, x in enumerate(items) if x.get("category") in VAGUE]
    ask = [(i, t) for i, t in ask if len(t) >= MIN_CONTENT_CHARS]
    if not ask:
        return items
    probabilities = model.predict_proba([t for _, t in ask])
    out = [dict(x) for x in items]
    for (i, _), p in zip(ask, probabilities):
        best = int(p.argmax())
        out[i]["guess"] = NAMES.get(model.classes_[best], model.classes_[best]) if p[best] >= model.threshold else "not clear"
    return out


def load(processed: Path):
    """The classifier trained for deployment, or None when it is not on this computer."""
    for name in ("event_classifier_final.joblib", "event_classifier.joblib"):
        path = Path(processed) / "models" / name
        if path.exists():
            try:
                from nifty_analyser.documents.event_classifier import EventClassifier

                return EventClassifier.load(path)
            except Exception:  # noqa: BLE001  an unreadable model hides the tags, never the page
                return None
    return None
