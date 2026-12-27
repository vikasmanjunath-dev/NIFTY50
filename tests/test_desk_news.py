from desk_site import filing, site
from nifty_analyser import desk
from nifty_analyser.desk import news
from nifty_analyser.ops import wording

RESULTS = filing(1, "INFY", "2026-12-18 10:00", "Outcome of Board Meeting", "Financial results approved", "https://example.org/a.pdf")
AGAIN = filing(2, "INFY", "2026-12-18 10:20", "Financial Result Updates", "Results")
PAPER = filing(3, "TCS", "2026-12-18 11:00", "Trading Window", "Trading window closure")
AUDITOR = filing(4, "TCS", "2026-12-18 12:00", "Change in Auditors", "Resignation of the statutory auditor")
LATER = filing(5, "TCS", "2026-12-19 09:00", "Updates", "not yet filed at the clock")


def test_filings_are_scored_joined_and_routine_ones_folded(tmp_path):
    out = desk.run(site(tmp_path, [RESULTS, AGAIN, PAPER, LATER], [AUDITOR]), "impact", {})
    rows = out["tables"][0]["rows"]
    assert out["asof"] == "2026-12-18" and [t[1] for t in out["tiles"]] == ["4", "3", "1"]
    assert rows[0][1]["text"] == "TCS" and "auditor leaving" in rows[0][3]              # flags lead, from the second feed
    results = rows[1]
    assert int(results[2]) > 60 and "(2 filings)" in results[3] and "usual range" in results[4]
    later = desk.Store(tmp_path / "processed", lambda: LATER["available_time"])
    assert len(desk.run(later, "impact", {"day": "2026-12-18", "all": "yes"})["tables"][0]["rows"]) == 3


def test_red_flags_match_phrases_not_releases():
    assert news.flags("Updates", "Release of pledge of shares") == []
    assert news.flags("Updates", "Creation of pledge over shares") == ["shares pledged"]
    assert news.flags("Resignation", "Resignation of Chief Financial Officer") == ["finance chief or CEO leaving"]
    assert news.flags("Press Release", "Company wins an order") == []


def test_missing_data_and_bad_input_read_as_text(tmp_path):
    store = site(tmp_path)
    assert "No filings" in desk.run(store, "impact", {})["empty"]
    assert "Days back" in desk.run(store, "flags", {"days": "abc"})["empty"]


def test_card_text_gives_no_advice():
    for spec in desk.listing():
        assert wording.banned(f"{spec['title']} {spec['about']}") == [], spec["key"]
