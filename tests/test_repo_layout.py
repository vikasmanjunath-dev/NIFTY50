"""Repository layout after the M39 splits. Tracker history lives in docs/reports/; the headings scripts/build_tracker_xlsx.py reads stay in TRACKER.md."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_history_is_outside_the_tracker():
    lines = (ROOT / "TRACKER.md").read_text().split("\n")
    order = [lines.index("## Checklist"), next(i for i, l in enumerate(lines) if l.startswith("## Known Simplifications")), lines.index("## Work Log")]
    assert order == sorted(order)
    assert not [l for l in lines if l.startswith("- 2026-") or l.startswith("### 2026-")], "dated history belongs in docs/reports/"
    for name in ("work_log.md", "tracker_changelog.md"):
        assert (ROOT / "docs" / "reports" / name).exists() and f"docs/reports/{name}" in "\n".join(lines)


def test_web_page_methods_live_in_route_modules_and_are_reachable_from_webdata():
    from nifty_analyser.ops.web import WebData
    groups = {c.__name__: c.__module__ for c in WebData.__mro__[1:-1]}
    assert len(groups) == 5 and all(m.startswith("nifty_analyser.ops.routes.") for m in groups.values()), groups


def test_scripts_are_grouped_and_scheduled_ones_stay_put():
    scripts = ROOT / "scripts"
    assert not list(scripts.glob("run_vol_auc*.py")) and list((scripts / "study").glob("run_*.py")) and list((scripts / "oneoff").glob("*.py"))
    jobs = [*(scripts / "launchd").glob("*.plist"), scripts / "daily_publish.sh", scripts / "daily_refresh.py", ROOT / "Nifty Analyser.command"]
    for job in jobs:
        for name in re.findall(r"\b\w+\.(?:py|sh)\b", job.read_text()):
            assert not list(scripts.glob(f"*/{name}")), f"{job.name} needs scripts/{name}"
