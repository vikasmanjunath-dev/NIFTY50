"""Planning files stay consistent: unique ids, every key result and task traced, no references to things that do not exist."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
read = lambda name: (ROOT / name).read_text()


def test_ids_trace_across_goals_blueprint_plan_and_tracker():
    goals, blueprint, plan = read("goals.md"), read("blueprint.md"), read("PLAN.md")
    tracker = read("TRACKER.md").split("## Execution tracker")[1]
    krs = re.findall(r"^\| (KR\d+\.\d) ", goals, re.M)
    risks = re.findall(r"^\| (R-\d\d) ", blueprint, re.M)
    rows = [r.split("|") for r in re.findall(r"^\| T-\d{3} .*$", tracker, re.M)]
    tasks = [r[1].strip() for r in rows]
    for ids in (krs, risks, tasks):
        assert ids and len(ids) == len(set(ids))
    traced = " ".join(r[-2] for r in rows)
    assert not [k for k in krs if k not in traced], "key result without a task"
    assert not [t for t, r in zip(tasks, rows) if not re.search(r"KR\d+\.\d|R-\d\d", r[-2])], "task traces to nothing"
    assert not [r for r in risks if r not in traced], "risk without a task"
    everything = goals + blueprint + plan + tracker
    assert set(re.findall(r"KR\d+\.\d", everything)) <= set(krs)
    assert set(re.findall(r"\bR-\d\d\b", everything)) <= set(risks)
    assert set(re.findall(r"T-\d{3}", everything)) <= set(tasks)
    assert set(re.findall(r"D-\d{3}", everything)) <= set(re.findall(r"^\| (D-\d{3}) ", blueprint, re.M))
    assert {r[2].strip() for r in rows} <= set(re.findall(r"^\| (M\d+)[ ]", plan, re.M))
    assert "TBD" not in everything


def test_planning_links_resolve():
    for name in ("goals.md", "blueprint.md", "PLAN.md"):
        for target in re.findall(r"\]\((?!https?:|#)([^)#]+)", read(name)):
            assert (ROOT / target).exists(), f"{name} -> {target}"


def _year_tasks():
    """Tracker rows from T-220 on, the ones with Files and Check in their acceptance cell."""
    out = {}
    for line in read("TRACKER.md").split("## Execution tracker")[1].split("\n"):
        if re.match(r"\| T-\d{3} ", line) and int(line[4:7]) >= 220:
            c = [x.strip() for x in re.split(r"(?<!\\)\|", line)]
            out[c[1]] = {"m": int(c[2][1:]), "hours": int(c[6]), "status": c[7], "deps": re.findall(r"T-\d{3}", c[8]), "accept": c[9]}
    return out


def test_plan_hours_and_counts_match_the_tracker():
    tasks, plan = _year_tasks(), read("PLAN.md")
    rows = re.findall(r"^\| M(2[6-9]|3\d) \|.*?\((\d+)\) \|.*?\| (\d+) / \d+ \(\d+\) \|", plan, re.M)
    assert len(rows) == 14
    for m, count, hours in rows:
        mine = [t for t in tasks.values() if t["m"] == int(m)]
        assert (len(mine), sum(t["hours"] for t in mine if t["status"] != "⏸")) == (int(count), int(hours)), f"M{m}"
    new = [t for k, t in tasks.items() if int(k[2:]) >= 239]
    assert f"| New tasks ({len(new)}) P50 | {sum(t['hours'] for t in new if t['status'] != '⏸')} |" in plan
    buffered, capacity = (int(re.search(p, plan)[1]) for p in (r"buffer on P90 \| (\d+) \|", r"\(A-15\) `\[A\]` \| (\d+) \|"))
    assert buffered <= capacity, "the year is over capacity: apply the cut order"


def test_weeks_stay_within_capacity_and_respect_dependencies():
    tasks = _year_tasks()
    section = read("PLAN.md").split("### Q1 week by week")[1].split("Fixed gates")[0]
    week_of = {}
    for n, (cell, hours) in enumerate(re.findall(r"^\| \d\d-\d\d \| (.*?) \| (\d+) \|$", section, re.M)):
        ids = re.findall(r"T-\d{3}", cell)
        assert int(hours) == sum(tasks[i]["hours"] for i in ids if tasks[i]["status"] != "✅") <= 22, cell
        week_of.update({i: n for i in ids})
    assert not [(i, d) for i, n in week_of.items() for d in tasks[i]["deps"] if week_of.get(d, -1) > n]


def test_open_tasks_name_real_places_and_a_check_that_can_still_fail():
    for tid, task in _year_tasks().items():
        files, command = re.search(r"Files: (.*?)\. Check: `(.*)`$", task["accept"]).groups()
        for path in re.findall(r"`([^`]+)`", files):
            top = path.split("/")[0]
            assert top == "." or (ROOT / top).exists() or top == "requirements.lock", f"{tid}: {path}"
        if task["status"] != "⬜":
            continue
        named = re.findall(r"tests/\S+\.py", command)
        if command.startswith("pytest") and named:
            assert not all((ROOT / f).exists() for f in named), f"{tid}: every named test already exists"
        found = re.match(r"grep -n '(.*)' (\S+)$", command)
        if found and (ROOT / found[2]).exists():
            assert not re.search(found[1], (ROOT / found[2]).read_text(), re.M), f"{tid}: the check passes before the work"
