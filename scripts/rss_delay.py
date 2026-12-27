"""Measure how late a filing reaches this computer through the exchange's RSS feed. Runs only when you run it; nothing schedules it.

Each poll reads the feed once and appends every item not seen before with the time the exchange stamped and the time it arrived here.
Polls are at least 60 seconds apart and stop after --minutes. Check the exchange's terms before using it. The default address answered on 27 December 2026.

  python3 scripts/rss_delay.py --run --minutes 30      # poll and record to data/processed/rss_delay.csv
  python3 scripts/rss_delay.py --report                # delay percentiles from what is recorded
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_PROCESSED_DIR  # noqa: E402

URL = "https://nsearchives.nseindia.com/content/RSS/Online_announcements.xml"
IST = timezone(timedelta(hours=5, minutes=30))
HEAD = ["key", "published", "received", "delay_s", "title"]
EVERY = 60


def stamp(text: str) -> datetime | None:
    """An RSS date, or the exchange's '27-Dec-2026 10:15:00'; a time without a zone is India time."""
    text = (text or "").strip()
    for fmt in ("%d-%b-%Y %H:%M:%S", "%d-%m-%Y %H:%M:%S"):
        try:
            return datetime.strptime(text, fmt).replace(tzinfo=IST)
        except ValueError:
            pass
    try:
        out = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        return None
    return out if out.tzinfo else out.replace(tzinfo=IST)


def items(xml: bytes) -> list[tuple[str, datetime, str]]:
    out = []
    for item in ET.fromstring(xml).iter("item"):
        title, link = item.findtext("title", ""), item.findtext("link", "")
        at = stamp(item.findtext("pubDate", ""))
        if at:
            out.append((f"{link}|{at.isoformat()}|{title}", at, title))
    return out


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (personal delay check)"})
    with urllib.request.urlopen(req, timeout=20) as reply:
        return reply.read(5_000_000)


def record(path: Path, found: list, received: datetime, first: bool) -> int:
    """Append unseen items. On the first poll of a run the items were already waiting, so their delay is left blank."""
    seen = set()
    if path.exists():
        with path.open(newline="") as f:
            seen = {r["key"] for r in csv.DictReader(f)}
    new = [x for x in found if x[0] not in seen]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", newline="") as f:
        w = csv.writer(f)
        if f.tell() == 0:
            w.writerow(HEAD)
        for key, at, title in new:
            w.writerow([key, at.isoformat(), received.isoformat(), "" if first else f"{(received - at).total_seconds():.0f}", title])
    return len(new)


def report(path: Path) -> str:
    if not path.exists():
        return "Nothing recorded yet."
    with path.open(newline="") as f:
        d = sorted(float(r["delay_s"]) for r in csv.DictReader(f) if r["delay_s"])
    if not d:
        return "No item has arrived while the script was watching."
    at = lambda q: d[min(int(q * len(d)), len(d) - 1)]
    return f"{len(d)} items. Delay from the feed's own time stamp: median {at(0.5):.0f}s, 90th percentile {at(0.9):.0f}s, longest {d[-1]:.0f}s. Polled every {EVERY}s or more, so each figure includes up to one interval."


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", action="store_true", help="actually poll the feed; without it nothing is fetched")
    p.add_argument("--report", action="store_true")
    p.add_argument("--minutes", type=float, default=30)
    p.add_argument("--every", type=float, default=EVERY, help=f"seconds between polls, at least {EVERY}")
    p.add_argument("--url", default=URL)
    p.add_argument("--out", type=Path, default=DATA_PROCESSED_DIR / "rss_delay.csv")
    a = p.parse_args(argv)
    if a.report:
        print(report(a.out))
        return 0
    if not a.run:
        print("Off. Add --run to poll the feed, or --report to read what is recorded.")
        return 0
    end, first, failures = time.monotonic() + a.minutes * 60, True, 0
    while time.monotonic() < end:
        try:
            n = record(a.out, items(fetch(a.url)), datetime.now(IST), first)
            first, failures = False, 0
            print(f"{datetime.now(IST):%H:%M:%S} {n} new")
        except (OSError, ET.ParseError) as exc:
            failures += 1
            print(f"poll failed: {exc}")
            if failures >= 3:
                print("Three failures in a row; stopping rather than pressing the server.")
                return 1
        time.sleep(max(a.every, EVERY))
    print(report(a.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
