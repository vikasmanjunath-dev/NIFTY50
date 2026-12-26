"""Research-set intraday bars: the public 1-minute NSE dataset on Hugging Face (MIT, sourced from Upstox), 59 names, 2022 to 2026-11 (T-172, T-173).
Only row groups holding our symbols are read, into memory; 1-minute rows are aggregated to 5- and 15-minute bars and only those are written,
to data/raw/intraday_research/interval=<i>/YYYY-MM.parquet. Needs no account. `--plan` prints the planned transfer and writes nothing."""
import sys
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
from huggingface_hub import HfFileSystem

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.instrument_master import ingestible_instrument_ids
from nifty_analyser.data.intraday_bars import IST, resample

BASE = "datasets/xxparthparekhxx/indian-stock-market-minute-data/minute"
COLUMNS = ["symbol", "timestamp", "open", "high", "low", "close", "volume"]
BUDGET = 1.9e9
OUT = DATA_RAW_DIR / "intraday_research"


def to_bars(rows: pd.DataFrame) -> pd.DataFrame:
    t = pd.to_datetime(rows.timestamp)
    t = t.dt.tz_localize(IST) if t.dt.tz is None else t.dt.tz_convert(IST)
    return rows.assign(event_time=t)[["symbol", "event_time", "open", "high", "low", "close", "volume"]]


def save(parts: dict[str, list[pd.DataFrame]]) -> None:
    for interval, frames in parts.items():
        if not frames:
            continue
        df = pd.concat(frames, ignore_index=True)
        folder = OUT / f"interval={interval}"
        folder.mkdir(parents=True, exist_ok=True)
        month = df.event_time.dt.strftime("%Y-%m")
        for m, g in df.groupby(month):
            f = folder / f"{m}.parquet"
            if f.exists():
                g = pd.concat([pd.read_parquet(f), g]).drop_duplicates(["symbol", "event_time"])
            g.sort_values(["symbol", "event_time"]).to_parquet(f, index=False)


def main() -> int:
    fs = HfFileSystem(token=False)
    want = sorted({i.split(":")[1] for i in ingestible_instrument_ids()})
    plan, total = [], 0
    for path in sorted(fs.ls(BASE, detail=False)):
        with fs.open(path, "rb", block_size=2**20) as f:
            meta = pq.ParquetFile(f).metadata
        groups = []
        for i in range(meta.num_row_groups):
            st = meta.row_group(i).column(0).statistics
            if any(st.min <= w <= st.max for w in want):
                groups.append(i)
                total += sum(meta.row_group(i).column(c).total_compressed_size for c in range(len(COLUMNS)))
        plan.append((path, groups))
    print(f"planned transfer {total / 1e6:.0f} MB in {sum(len(g) for _, g in plan)} row groups of {len(plan)} files", flush=True)
    if "--plan" in sys.argv[1:]:
        return 0
    if total > BUDGET:
        sys.exit("over the byte budget; nothing downloaded")
    carry = None
    for path, groups in plan:
        parts = {"5m": [], "15m": []}
        with fs.open(path, "rb", block_size=4 * 2**20) as f:
            pf = pq.ParquetFile(f)
            for i in groups:
                rows = pf.read_row_group(i, columns=COLUMNS).to_pandas()
                rows = rows[rows.symbol.isin(want)]
                if carry is not None:
                    rows = pd.concat([carry, rows], ignore_index=True)
                if rows.empty:
                    carry = None
                    continue
                last = rows.symbol.iloc[-1]
                carry, done = rows[rows.symbol == last], rows[rows.symbol != last]
                if len(done):
                    one = to_bars(done)
                    for interval in parts:
                        parts[interval].append(resample(one, interval))
        save(parts)
        print(path.rsplit("/", 1)[1], "done", flush=True)
    if carry is not None and len(carry):
        one = to_bars(carry)
        save({interval: [resample(one, interval)] for interval in ("5m", "15m")})
    print("done", flush=True)
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
