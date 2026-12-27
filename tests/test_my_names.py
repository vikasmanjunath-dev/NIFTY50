"""The Watchlist switch on Today narrows meetings, results and changes to watched or held names (F-028)."""
from appsource import WEB


def test_every_today_section_uses_the_same_filter():
    app = (WEB / "app.js").read_text()
    assert 'const mine = (x) => state.only === "all" || watch.has(x.id) || holdings.has(x.id);' in app
    for part in ("data.upcoming.filter(mine)", "(data.reported || []).filter(mine)", "(c?.rows || []).filter(mine)", "None announced for your names."):
        assert part in app, part


def test_the_printed_summary_has_what_is_coming():
    app = (WEB / "app.js").read_text()
    for part in ('"Next ex-date", "Latest filing"', "exDate(r.id), latest(r.id)", "not available"):
        assert part in app, part
