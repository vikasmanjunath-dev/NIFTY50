"""T-025: stream the public 1-minute NSE data again (approved) and keep only each symbol's half-hour variance shares.
Nothing raw is written. Same source, byte budget and row-group filtering as backfill_intraday.py."""
import sys
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / d) for d in ("", "study", "oneoff")]
from backfill_intraday import BASE, BUDGET, COLUMNS

from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.instrument_master import ingestible_instrument_ids
from nifty_analyser.features.volatility_intraday import time_of_day

OUT = DATA_RAW_DIR / "intraday" / "time_of_day.parquet"


def main():
    fs = HfFileSystem(token=False)
    want = sorted({i.split(":")[1] for i in ingestible_instrument_ids()})
    plan, total = [], 0
    for path in sorted(fs.ls(BASE, detail=False)):
        with fs.open(path, "rb", block_size=2**20) as f:
            meta = pq.ParquetFile(f).metadata
        groups = [i for i in range(meta.num_row_groups)
                  if any(meta.row_group(i).column(0).statistics.min <= w <= meta.row_group(i).column(0).statistics.max for w in want)]
        total += sum(meta.row_group(i).column(c).total_compressed_size for i in groups for c in range(len(COLUMNS)))
        plan.append((path, groups))
    print(f"planned transfer {total / 1e6:.0f} MB", flush=True)
    if total > BUDGET:
        sys.exit("over the byte budget; nothing downloaded")
    held: dict[str, list] = {}   # a symbol's rows are contiguous but can span row groups and files
    parts = []

    def flush(keep: str | None):
        for symbol in [s for s in held if s != keep]:
            parts.append(time_of_day(pd.concat(held.pop(symbol), ignore_index=True)))

    for path, groups in plan:
        with fs.open(path, "rb", block_size=4 * 2**20) as f:
            pf = pq.ParquetFile(f)
            for i in groups:
                rows = pf.read_row_group(i, columns=COLUMNS).to_pandas()
                rows = rows[rows.symbol.isin(want)]
                if rows.empty:
                    continue
                for symbol, g in rows.groupby("symbol", sort=False):
                    held.setdefault(symbol, []).append(g[g.timestamp >= g.timestamp.max() - pd.Timedelta(days=600)])
                flush(rows.symbol.iloc[-1])
        print(path.rsplit("/", 1)[1], "done", flush=True)
    flush(None)
    out = pd.concat(parts, ignore_index=True)
    assert not out.duplicated(["symbol", "bucket"]).any(), "a symbol was summarised twice"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(OUT, index=False)
    print(f"DONE symbols {out.symbol.nunique()} rows {len(out)} missing {sorted(set(want) - set(out.symbol))}")


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
