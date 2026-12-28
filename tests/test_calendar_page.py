"""Weekend events sit with the following Monday (T-284)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser/web"


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_events_across_a_weekend_are_grouped(tmp_path):
    for name in ("calendar.js", "ui.js"):
        (tmp_path / name).write_text((WEB / name).read_text())
    (tmp_path / "package.json").write_text('{"type":"module"}')
    events = [{"date": d, "symbol": d} for d in ("2026-12-26", "2026-12-27", "2026-12-28", "2026-12-25")]
    (tmp_path / "run.js").write_text(f'import {{ byDay }} from "./calendar.js"; console.log(JSON.stringify(byDay({json.dumps(events)}).map(([d, l]) => [d, l.length])));')
    out = subprocess.run(["node", "run.js"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [["2026-12-25", 1], ["2026-12-28", 3]]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_watched_names_are_listed_with_holdings(tmp_path):
    for name in ("calendar.js", "ui.js"):
        (tmp_path / name).write_text((WEB / name).read_text())
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "run.js").write_text('import { holdingsNote } from "./calendar.js"; console.log(JSON.stringify([holdingsNote(0, 0, 0), holdingsNote(2, 1, 3)]));')
    out = subprocess.run(["node", "run.js"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["Star a stock or add holdings on the Portfolio page to see theirs first.", "3 announced for your names, 1 of them in the next 7 days."]
    assert "[...holdings.keys(), ...watch]" in (WEB / "app.js").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_calendar_file_has_one_escaped_event_per_row(tmp_path):
    for name in ("calendar.js", "ui.js"):
        (tmp_path / name).write_text((WEB / name).read_text())
    (tmp_path / "package.json").write_text('{"type":"module"}')
    events = [{"id": "NSE:INFY", "symbol": "INFY", "date": "2026-12-31", "kind": "ex_date", "detail": "Dividend - Rs 1,000; x\\y\nz " + "é" * 90},
              {"id": "NSE:TCS", "symbol": "TCS", "date": "2027-01-05", "kind": "results", "detail": "board meeting"}]
    (tmp_path / "run.js").write_text(f'import {{ icsText }} from "./calendar.js"; process.stdout.write(icsText({json.dumps(events)}, "2026-12-27"));')
    out = subprocess.run(["node", "run.js"], cwd=tmp_path, capture_output=True, check=True).stdout.decode()
    assert out.count("BEGIN:VEVENT") == 2 and out.endswith("END:VCALENDAR\r\n") and all(len(x.encode()) <= 75 for x in out.split("\r\n"))
    whole = out.replace("\r\n ", "")
    assert "DTSTART;VALUE=DATE:20261231\r\nDTEND;VALUE=DATE:20270101" in whole and "Rs 1\\,000\\; x\\\\y\\nz" in whole


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_coming_for_my_names_is_two_weeks_and_only_mine():
    source = (WEB / "calendar.js").read_text()
    a = source.index("export function comingFor(")
    script = source[a:source.index("\n}\n", a) + 3].replace("export ", "") + """
const e = (id, date) => ({id, symbol: id, date});
console.log(JSON.stringify(comingFor([e("A","2026-01-20"), e("A","2026-01-05"), e("B","2026-01-06"), e("A","2026-01-21"), e("A","2026-01-04")], new Set(["A"]), "2026-01-05").map((x) => x.date)));"""
    assert json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout) == ["2026-01-05"]


def test_a_holiday_gap_is_found_and_a_plain_weekend_is_not():
    from nifty_analyser.features.calendar import next_gap
    assert next_gap("2026-10-01", set()) is None
    assert next_gap("2026-09-30", {"2026-10-02"}) == {"first": "2026-10-02", "last": "2026-10-04", "reopens": "2026-10-05"}
    assert next_gap("2026-10-03", {"2026-10-02"})["first"] == "2026-10-03"      # asked inside it: what is left of it
