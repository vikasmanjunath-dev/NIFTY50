"""Save NSE's corporate actions since 2020 and its symbol-change list (T-129)."""
import http.cookiejar
import json
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.bhavcopy import _HEADERS
from nifty_analyser.data.timestamps import write_text_atomic

URL = "https://www.nseindia.com/api/corporates-corporateActions?index=equities&from_date={}&to_date={}"
RENAMES = "https://nsearchives.nseindia.com/content/equities/symbolchange.csv"


def main() -> None:
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    headers = {**_HEADERS, "Accept": "application/json", "Referer": "https://www.nseindia.com/companies-listing/corporate-filings-actions"}
    get = lambda url: opener.open(urllib.request.Request(url, headers=headers), timeout=60).read()  # noqa: E731
    today = pd.Timestamp.now(tz="Asia/Kolkata")
    records = []
    ahead = (today + pd.Timedelta(days=60)).tz_localize(None)      # late in the year the announced ex-dates are next year's
    for year in range(2020, ahead.year + 1):
        end = min(pd.Timestamp(f"{year}-12-31"), ahead)
        part = json.loads(get(URL.format(f"01-01-{year}", end.strftime("%d-%m-%Y"))))
        if not part and year <= today.year:      # early on, next year may have nothing announced
            sys.exit(f"{year}: empty answer, keeping the old file")
        records += part
        time.sleep(1)
    changes = get(RENAMES).decode("latin-1")
    write_text_atomic(DATA_RAW_DIR / "corporate_actions.json", json.dumps(records))
    write_text_atomic(DATA_RAW_DIR / "symbol_changes.csv", changes)
    print(f"actions {len(records)}, symbol changes {len(changes.splitlines())}")


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
