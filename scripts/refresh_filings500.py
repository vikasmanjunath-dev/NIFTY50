"""Keep the last 120 days of exchange filings for index stocks outside the Nifty 50 (category and headline only), for the
same-day filings line on the Nifty 500 unusual-moves list. One whole-exchange request for the last 30 days; old rows are kept."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.documents.ingest import _to_document_row, fetch_announcements_window_universe
from run_vol_unseen import n50_symbols

PATH = DATA_RAW_DIR / "announcements500.parquet"
KEEP_DAYS, WINDOW_DAYS = 120, 30
COLUMNS = ["instrument_id", "doc_id", "event_time", "category", "headline"]


def main() -> int:
    members = set(pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "segment"]).dropna().symbol) - n50_symbols()
    end = pd.Timestamp.now(tz="Asia/Kolkata").tz_localize(None).normalize()
    records = fetch_announcements_window_universe(end - pd.Timedelta(days=WINDOW_DAYS), end)
    rows = []
    for r in records:
        if r.get("symbol") in members:
            try:
                d = _to_document_row(r, f"NSE:{r['symbol']}")
            except (ValueError, TypeError):
                continue
            rows.append({"instrument_id": d["instrument_id"], "doc_id": d["doc_id"], "event_time": d["event_time"], "category": d["category"],
                         "headline": (d["text"] or "")[:160]})
    if not rows:
        sys.exit("nothing returned (NSE unavailable?); keeping the old file")
    new = pd.DataFrame(rows, columns=COLUMNS)
    old = pd.read_parquet(PATH) if PATH.exists() else new.iloc[:0]
    out = pd.concat([old, new], ignore_index=True).drop_duplicates("doc_id", keep="last")
    out = out[out.event_time >= out.event_time.max() - pd.Timedelta(days=KEEP_DAYS)].sort_values("event_time")
    tmp = PATH.with_suffix(".tmp")
    out.to_parquet(tmp, index=False)
    tmp.replace(PATH)
    print(f"filings: {len(new)} fetched, {len(out)} kept, {out.instrument_id.nunique()} stocks")
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
