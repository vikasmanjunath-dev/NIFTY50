"""Repository layout after the M39 splits. Tracker history lives in docs/reports/; the headings scripts/build_tracker_xlsx.py reads stay in TRACKER.md."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_history_is_outside_the_tracker():
    lines = (ROOT / "TRACKER.md").read_text().split("\n")
    order = [lines.index("## Checklist"), next(i for i, l in enumerate(lines) if l.startswith("## Known Simplifications")), lines.index("## Work Log")]
    assert order == sorted(order)
    assert not [l for l in lines if l.startswith("- 2026-") or l.startswith("### 2026-")], "dated history belongs in docs/reports/"
    for name in ("work_log.md", "tracker_changelog.md"):
        assert (ROOT / "docs" / "reports" / name).exists() and f"docs/reports/{name}" in "\n".join(lines)
