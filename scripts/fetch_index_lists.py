"""Save today's official index member lists under data/raw/index_lists/<date>/ (T-130, T-132)."""
import sys
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.bhavcopy import _HEADERS
from nifty_analyser.data.universe500 import LISTS, URL
from nifty_analyser.data.timestamps import write_text_atomic


def main() -> None:
    folder = DATA_RAW_DIR / "index_lists" / str(pd.Timestamp.now(tz="Asia/Kolkata").date())
    texts = {}
    for name in LISTS:
        with urllib.request.urlopen(urllib.request.Request(URL.format(name=name), headers=_HEADERS), timeout=30) as r:
            texts[name] = r.read().decode("utf-8-sig")
        if not texts[name].startswith("Company Name,Industry,Symbol"):
            sys.exit(f"{name}: unexpected file, nothing saved")
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in texts.items():
        write_text_atomic(folder / f"{name}.csv", text)
        print(name, len(text.splitlines()) - 1)
    for name, url in (("equity_list.csv", "https://nsearchives.nseindia.com/content/equities/EQUITY_L.csv"),
                      ("etf_list.csv", "https://nsearchives.nseindia.com/content/equities/eq_etfseclist.csv")):
        with urllib.request.urlopen(urllib.request.Request(url, headers=_HEADERS), timeout=30) as r:
            text = r.read().decode("utf-8-sig")
        if "ISIN" not in text.splitlines()[0].upper():
            sys.exit(f"{name}: unexpected file")
        write_text_atomic(DATA_RAW_DIR / name, text)
        print(name, len(text.splitlines()) - 1)


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
