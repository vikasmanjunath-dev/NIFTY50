"""A filing flag stays hidden until a person's labels show it is right nine times in ten (T-288, docs/FLAG_RULE.md)."""
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "study"))
import run_flag_study as study


def filings():
    rows = [("Resignation", "A director has resigned")] * 300 + [("Credit Rating", "rating update")] * 300
    rows += [("Updates", "promoter created a pledge on shares")] * 7 + [("Change in Auditors", "about Change in Auditors")] * 100
    rows += [("Updates", "newspaper notice")] * 50
    return pd.DataFrame([{"doc_id": f"d{i:04d}", "instrument_id": "NSE:A", "event_time": "2026-01-01", "category": c, "text": t,
                          "attachment_url": ""} for i, (c, t) in enumerate(rows)])


def test_patterns():
    f = pd.DataFrame({"category": ["Resignation of Statutory Auditor", "Updates", "Updates"],
                      "text": ["x", "Our statutory auditors have resigned", "Trading window closed"]})
    assert study.flagged(f, "auditor").tolist() == [True, True, False]
    assert study.flagged(f, "resignation").tolist() == [False, True, False]
    assert not study.flagged(f, "pledge").any()


def test_sample_is_200_blank_and_the_same_every_time():
    a, b = study.draw(filings()), study.draw(filings())
    assert len(a) == 200 and a.doc_id.is_unique and (a.human_label == "").all() and a.doc_id.tolist() == b.doc_id.tolist()
    counts = a.flag.value_counts()
    assert counts["pledge"] == 7 and counts.drop("pledge").between(64, 65).all()


def test_no_labels_means_nothing_measured_and_nothing_shown():
    out = study.assess(study.draw(filings()))
    assert out["status"] == "no human labels yet"
    assert all(f["precision"] is None and not f["shown"] for f in out["flags"].values())


def test_the_pass_rule():
    s = study.draw(filings())
    s["human_label"] = "y"
    rating = s.index[s.flag == "rating"]
    s.loc[rating[:8], "human_label"] = "u"                       # unsure counts against
    flags = study.assess(s)["flags"]
    assert flags["resignation"]["shown"] and not flags["rating"]["shown"]
    assert flags["pledge"]["precision"] == 1.0 and not flags["pledge"]["shown"]   # fewer than 30
    s.loc[s.index[s.flag == "resignation"][0], "human_label"] = ""
    assert not study.assess(s)["flags"]["resignation"]["shown"]     # unfinished


def test_labels_are_saved_and_a_bad_value_is_refused(tmp_path, monkeypatch):
    path = tmp_path / "s.csv"
    study.draw(filings()).to_csv(path, index=False)
    answers = iter(["x", "y", "q"])
    monkeypatch.setattr("builtins.input", lambda _: next(answers))
    study.label(path)
    assert (study.read_sample(path).human_label == "y").sum() == 1
    s = study.read_sample(path)
    s.loc[0, "human_label"] = "yes"
    s.to_csv(path, index=False)
    with pytest.raises(ValueError):
        study.read_sample(path)


def test_an_existing_sample_is_never_redrawn(tmp_path, monkeypatch):
    path = tmp_path / "s.csv"
    study.draw(filings()).head(5).to_csv(path, index=False)
    monkeypatch.setattr(study, "SAMPLE", path)
    monkeypatch.setattr(study, "REPORT", tmp_path / "r.json")
    monkeypatch.setattr(study, "load_filings", lambda: pytest.fail("redrawn"))
    assert study.main([]) == 0 and len(study.read_sample(path)) == 5
