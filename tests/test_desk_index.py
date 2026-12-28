"""The desk's front page (F-101 on): pure parts of web/deskindex.js, run under node."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB
from nifty_analyser import desk

node = pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")


def run(tmp_path, body):
    """Run `body` as a module beside a copy of deskindex.js, with the real card list as `cards`; returns what it prints as JSON."""
    for name in ("deskindex.js", "ui.js"):
        (tmp_path / name).write_text((WEB / name).read_text())
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "run.js").write_text(f'const cards = {json.dumps(desk.listing())};\nconst m = await import("./deskindex.js");\n' + body)
    return json.loads(subprocess.run(["node", "run.js"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)


@node
def test_search_uses_title_about_and_synonyms(tmp_path):
    out = run(tmp_path, 'const k = (q) => m.findCards(cards, q).map((c) => c.key);\nconsole.log(JSON.stringify([k("charges"), k("stop loss"), k("zzz"), k("").length]));')
    assert "cost" in out[0] and {"cost", "sizer"} <= set(out[1]) and out[2] == [] and out[3] == len(desk.CARDS)


def test_every_card_is_in_exactly_one_moment():
    from nifty_analyser.desk.core import WHEN

    listed = [key for keys in WHEN.values() for key in keys.split()]
    assert sorted(listed) == sorted(desk.CARDS)


@node
def test_start_row_names_real_cards(tmp_path):
    keys = run(tmp_path, "console.log(JSON.stringify(m.START.map((r) => r[0])));")
    assert len(keys) == 5 and set(keys) <= set(desk.CARDS)


@node
def test_unknown_stored_keys_are_ignored(tmp_path):
    assert run(tmp_path, 'console.log(JSON.stringify([m.known(cards, ["gone", "cost"]).map((c) => c.key), m.known(cards, "junk")]));') == [["cost"], []]


@node
def test_recent_is_newest_first_without_repeats(tmp_path):
    assert run(tmp_path, 'console.log(JSON.stringify(m.addRecent(["a", "b", "c", "d"], "c").concat(m.addRecent(["a", "b", "c", "d"], "e"))));') == list("cabdeabc")


@node
def test_routine_ticks_reset_on_the_next_indian_day(tmp_path):
    out = run(tmp_path, """const day = m.istDay(new Date("2026-12-27T20:00:00Z")), kept = { date: day, done: ["digest"] };
console.log(JSON.stringify([day, m.doneToday(kept, day), m.doneToday(kept, "2026-12-29"), m.ROUTINE.map((r) => r[0])]));""")
    assert out[:3] == ["2026-12-28", ["digest"], []] and set(out[3]) <= set(desk.CARDS)


def test_published_page_has_no_desk_entry():
    """The export must find the nav line to remove it; the jump box gets desk names only from the local server."""
    source = (WEB.parents[1] / "scripts" / "export_static.py").read_text()
    line = next(x for x in (WEB / "index.html").read_text().splitlines() if 'href="#/desk"' in x)
    assert line in source


def test_an_unknown_symbol_gets_close_stored_ones(tmp_path):
    import pandas as pd
    from desk_site import site

    store = site(tmp_path)
    pd.DataFrame({"symbol": ["INFY", "TCS", "TECHM"], "event_time": pd.to_datetime(["2026-12-18"] * 3)}).to_parquet(store.processed / "m500_days.parquet")
    said = desk.run(store, "memory", {"symbol": "nse:infi"})["empty"]
    assert "Close ones: INFY" in said and store.symbols() == ["INFY", "TCS", "TECHM"]


def test_links_from_other_pages_name_real_cards():
    keys = __import__("re").findall(r'\["[^"]+", "([a-z-]+)"\]', (WEB / "desklinks.js").read_text())
    assert keys and set(keys) <= set(desk.CARDS)


@node
def test_copied_link_never_carries_holdings_or_a_book(tmp_path):
    out = run(tmp_path, 'console.log(JSON.stringify(m.linkFor("http://x", "cost", [["price", "10"], ["holdings", "INFY:5"], ["book", "a,b"], ["qty", ""]])));')
    assert out == "http://x/#/desk/cost?price=10"


@node
def test_fields_are_checked_against_the_server_bounds(tmp_path):
    out = run(tmp_path, """const p = cards.find((c) => c.key === "cost").params[0];
console.log(JSON.stringify(["", "abc", "-1", "100"].map((v) => m.complaint(p, v))));""")
    assert out == ["Needed.", "A plain number, without commas or signs.", "Between 0.01 and 10000000.", ""]


def test_every_card_has_a_short_use_line():
    from nifty_analyser.ops import wording

    for c in desk.listing():
        assert c["use"].startswith("Use ") and 10 < len(c["use"]) <= 90, c["key"]
        assert wording.banned(c["use"]) == [], c["key"]


def test_every_card_says_how_to_read_it():
    from nifty_analyser.desk.help import HOW, how
    from nifty_analyser.ops import wording

    assert sorted(HOW) == sorted(desk.CARDS)
    for key in HOW:
        said = how(key)
        assert said["cannot"] and wording.banned(" ".join([said["cannot"], *(m for _, m in said["columns"])])) == [], key


def test_every_empty_card_has_a_next_step(tmp_path):
    from desk_site import site

    store = site(tmp_path)
    for spec in desk.listing():
        out = desk.run(store, spec["key"], {})
        assert not out.get("empty") or out["next"]["text"], spec["key"]
    assert "boxes above" in desk.run(store, "cost", {})["next"]["text"] and desk.run(store, "gap", {})["next"]["href"] == "#/system"


def test_replay_times_follow_the_stored_session(tmp_path):
    from desk_site import site
    from test_desk_replay import DAYS, write_bars

    store = site(tmp_path)
    write_bars(tmp_path, today_rows=72)     # a session that stopped at 15:15
    today, before = desk.run(store, "surprise", {})["replay"], desk.run(store, "surprise", {"day": DAYS[-2], "at": "09:30"})["replay"]
    assert (today["day"], today["at"], today["times"][-1]) == (DAYS[-1], "15:15", "15:15")
    assert (before["day"], before["at"], before["times"][-1], before["times"][0]) == (DAYS[-2], "09:30", "15:30", "09:20")
    assert "replay" not in desk.run(store, "cost", {})


def table_run(tmp_path, body):
    for name in ("table.js", "ui.js"):
        (tmp_path / name).write_text((WEB / name).read_text())
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "t.js").write_text('const t = await import("./table.js");\n' + body)
    return json.loads(subprocess.run(["node", "t.js"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)


@node
def test_signed_money_and_percent_cells_sort_as_numbers(tmp_path):
    out = table_run(tmp_path, """const rows = [["+2.0%"], ["−10.5%"], ["–"], ["₹1,200"], ["3.5×"]];
console.log(JSON.stringify([t.sorted(rows, 0, false).map((r) => r[0]), t.sorted(rows, 0, true).map((r) => r[0])]));""")
    assert out == [["−10.5%", "+2.0%", "3.5×", "₹1,200", "–"], ["₹1,200", "3.5×", "+2.0%", "−10.5%", "–"]]


@node
def test_own_names_are_found_in_single_cells_and_pairs(tmp_path):
    out = table_run(tmp_path, """const mine = new Set(["INFY"]);
console.log(JSON.stringify([t.ownRow([{ text: "INFY" }], mine), t.ownRow(["TCS, INFY"], mine), t.ownRow(["INFYX"], mine)]));""")
    assert out == [True, True, False]


@node
def test_day_and_month_cells_sort_by_date_across_the_new_year(tmp_path):
    out = table_run(tmp_path, """const rows = [["3 Jan 09:00"], ["26 Dec 19:46"], ["3 Dec 10:00"], ["26 Dec 08:00"]];
console.log(JSON.stringify(t.sorted(rows, 0, false).map((r) => r[0])));""")
    assert out == ["3 Dec 10:00", "26 Dec 08:00", "26 Dec 19:46", "3 Jan 09:00"]


def test_flags_and_cost_say_their_date(tmp_path):
    from desk_site import filing, site

    store = site(tmp_path, [filing(1, "AA", "2026-12-18 09:20", "Change in Auditors", "resignation of the auditor")])
    assert desk.run(store, "clarifications", {}).get("asof") in (None, "2026-12-18")
    assert desk.run(store, "cost", {"price": "100", "qty": "10"})["asof"] == "2026-12-18"
    assert desk.run(store, "flags", {}).get("asof") == "2026-12-18"


def test_sample_trade_book_parses_into_round_trips():
    from nifty_analyser.desk.trades import SAMPLE
    from nifty_analyser.features import journal_pairs as jp

    trips, _ = jp.pair(jp.parse(SAMPLE))
    assert len(trips) == 3


def test_the_chosen_trade_book_is_never_stored():
    source = (WEB / "desk.js").read_text()
    assert not any("chosen" in line and "Storage" in line for line in source.splitlines())


def test_guide_questions_link_to_real_cards():
    keys = __import__("re").findall(r'\?", "([a-z-]+)"\]', (WEB / "desklinks.js").read_text().split("QUESTIONS = ")[1].split(";")[0])
    assert len(keys) >= 10 and set(keys) <= set(desk.CARDS)


def test_today_links_point_at_real_cards():
    keys = __import__("re").findall(r'\["[^"]+", "([a-z-]*)"\]', (WEB / "today_desk.js").read_text())
    assert set(keys) - {""} <= set(desk.CARDS) and "digest" in keys


def test_desk_words_are_each_defined_once():
    source = (WEB / "guide.js").read_text()
    for word in ("Range", "Usual", "Regime", "Breadth", "Delivery"):
        assert source.count(f'["{word}", ') == 1, word


def test_the_list_dates_each_card_and_skips_weekends(tmp_path):
    import pandas as pd
    from desk_site import site
    from nifty_analyser.desk.core import dated

    store = site(tmp_path)          # now is Friday 2026-12-18
    for day, old in (("2026-12-11", False), ("2026-12-10", True)):
        pd.DataFrame({"event_time": pd.to_datetime([day]).tz_localize("Asia/Kolkata")}).to_parquet(store.raw / "NSE_NIFTY50_INDEX.parquet")
        store._cache.clear()
        specs = {c["key"]: c for c in dated(store)}
        assert (specs["regime"]["data_to"], specs["regime"]["old"]) == (day, old) and "data_to" not in specs["cost"] and "data_to" not in specs["impact"]


def test_day_labels_carry_the_year_only_when_it_is_not_this_one():
    import pandas as pd

    from nifty_analyser.desk.core import day_label
    now = pd.Timestamp("2027-01-04")
    assert day_label(pd.Timestamp("2026-12-31 15:30"), now) == "31 Dec 2026 15:30"
    assert day_label(pd.Timestamp("2027-01-02 09:00"), now) == "02 Jan 09:00"
    assert day_label(pd.Timestamp("2026-12-31"), now, clock=False) == "31 Dec 2026"
