"""T-288: how often is a filing warning flag right? The rule is docs/FLAG_RULE.md, written before any label.
Run: python3 scripts/study/run_flag_study.py          draws the 200-filing sample once, then reports on the labels so far
     python3 scripts/study/run_flag_study.py --label  a person labels: y yes, n no, u unsure, s skip, q quit (resumable)
Nothing here is read by the app: every flag stays hidden until a person's labels show precision of 0.9 or more."""
import argparse
import json
import math
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.config import DATA_RAW_DIR, REPORTS_DIR

SAMPLE = REPORTS_DIR / "flag_sample.csv"
REPORT = REPORTS_DIR / "flag_study.json"
SIZE, MINIMUM, PRECISION = 200, 30, 0.9

QUESTIONS = {
    "auditor": "Did a statutory auditor resign, get removed, or get replaced? (a routine re-appointment is no)",
    "resignation": "Did a director, key manager or senior manager resign? (retirement at term end or death is no)",
    "pledge": "Were a promoter's shares pledged or further encumbered, or a pledge invoked? (a release alone is no)",
    "rating": "Did a rating agency assign, reaffirm, change or withdraw the company's credit rating?",
}
PATTERNS = {   # flag: (exchange categories, text)
    "auditor": (r"^(?:Change in Auditors|Resignation of Statutory Auditor)$",
                r"\bauditors?\b.{0,80}\b(?:resign\w*|remov\w+|casual vacancy)|\b(?:resign\w*|remov\w+|casual vacancy)\b.{0,80}\bauditors?\b"
                r"|\bchange in (?:the )?(?:statutory )?auditors?\b"),
    "resignation": (r"^Resignation(?!.*Auditor)", r"\bresign(?:s|ed|ation|ations)?\b"),
    "pledge": (r"(?!)", r"\b(?:pledg\w+|encumbr\w+)"),
    "rating": (r"^Credit Rating", r"\bcredit rating"),
}


def load_filings(directory: Path = DATA_RAW_DIR) -> pd.DataFrame:
    full = pd.read_parquet(directory / "announcements_nifty50.parquet")[["doc_id", "instrument_id", "event_time", "category", "text", "attachment_url"]]
    short = pd.read_parquet(directory / "announcements500.parquet").rename(columns={"headline": "text"})
    short = short[["doc_id", "instrument_id", "event_time", "category", "text"]]
    for frame in (full, short):
        frame["event_time"] = pd.to_datetime(frame.event_time, utc=True).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
    return pd.concat([full, short], ignore_index=True).drop_duplicates("doc_id").reset_index(drop=True)


def flagged(filings: pd.DataFrame, flag: str) -> pd.Series:
    category, text = PATTERNS[flag]
    return (filings.category.fillna("").str.contains(re.compile(category, re.I))
            | filings.text.fillna("").str.contains(re.compile(text, re.I)))


def draw(filings: pd.DataFrame, size: int = SIZE, seed: int = 0) -> pd.DataFrame:
    """Equal shares; a flag with fewer matches gives all it has and the rest share what is left. A filing appears once."""
    pools = {f: filings[flagged(filings, f)].sort_values("doc_id") for f in PATTERNS}
    taken: set[str] = set()
    parts, left = [], size
    for i, flag in enumerate(sorted(pools, key=lambda f: len(pools[f]))):
        pool = pools[flag][~pools[flag].doc_id.isin(taken)]
        part = pool.sample(min(len(pool), left // (len(pools) - i)), random_state=seed).assign(flag=flag, matched=len(pools[flag]))
        taken |= set(part.doc_id)
        left -= len(part)
        parts.append(part)
    out = pd.concat(parts).sample(frac=1, random_state=seed)   # mixed, so one answer does not prompt the next
    return out.assign(human_label="")[["doc_id", "instrument_id", "event_time", "flag", "matched", "category", "text", "attachment_url", "human_label"]]


def read_sample(path: Path) -> pd.DataFrame:
    sample = pd.read_csv(path, dtype=str, keep_default_na=False)
    bad = sorted(set(sample.human_label) - {"", "y", "n", "u"})
    if bad:
        raise ValueError(f"human_label must be y, n, u or blank, found {bad}")
    return sample


def wilson(yes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    p = yes / n
    centre, half = p + z * z / (2 * n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n)


def assess(sample: pd.DataFrame) -> dict:
    flags = {}
    for flag in PATTERNS:
        rows = sample[sample.flag == flag]
        labelled, yes = int((rows.human_label != "").sum()), int((rows.human_label == "y").sum())
        complete = len(rows) > 0 and labelled == len(rows)
        precision = yes / labelled if complete else None
        flags[flag] = {"matched": int(rows.matched.iloc[0]) if len(rows) else 0, "sampled": len(rows), "labelled": labelled,
                       "yes": yes, "precision": None if precision is None else round(precision, 3),
                       "ci95": [round(v, 3) for v in wilson(yes, labelled)] if complete else None,
                       "shown": bool(complete and labelled >= MINIMUM and precision >= PRECISION)}
    total = sum(f["labelled"] for f in flags.values())
    status = "no human labels yet" if total == 0 else "labelling unfinished" if total < len(sample) else "labelled"
    return {"rule": "docs/FLAG_RULE.md", "status": status, "sampled": len(sample), "labelled": total, "flags": flags}


def label(path: Path) -> None:
    sample = read_sample(path)
    todo = sample.index[sample.human_label == ""]
    print(f"{len(sample) - len(todo)} labelled, {len(todo)} remaining. y yes / n no / u unsure | s skip | q quit")
    for count, i in enumerate(todo, 1):
        r = sample.loc[i]
        print(f"\n[{count}/{len(todo)}] {r.instrument_id} {r.event_time}  ({r.category})\n  {r.text[:600]}"
              + (f"\n  {r.attachment_url}" if r.attachment_url else "") + f"\n  {QUESTIONS[r.flag]}")
        while True:
            try:
                answer = input("  y/n/u> ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                answer = "q"
            if answer in ("y", "n", "u", "s", "q"):
                break
        if answer == "q":
            break
        if answer != "s":
            sample.loc[i, "human_label"] = answer
            tmp = path.with_suffix(".tmp")
            sample.to_csv(tmp, index=False)
            tmp.replace(path)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--label", action="store_true")
    args = parser.parse_args(argv)
    if not SAMPLE.exists():   # drawn once: a redraw would throw labels away or let the sample be chosen
        draw(load_filings()).to_csv(SAMPLE, index=False)
    if args.label:
        label(SAMPLE)
    out = assess(read_sample(SAMPLE))
    REPORT.write_text(json.dumps(out, indent=1) + "\n")
    print(f"{out['status']}: {out['labelled']} of {out['sampled']} filings labelled by a person")
    for flag, f in out["flags"].items():
        precision = "not measured" if f["precision"] is None else f"precision {f['precision']:.2f} (95% {f['ci95'][0]:.2f}-{f['ci95'][1]:.2f})"
        print(f"  {flag}: matched {f['matched']}, sampled {f['sampled']}, labelled {f['labelled']}, {precision}, {'shown' if f['shown'] else 'hidden'}")
    if out["labelled"] < out["sampled"]:
        print("Label them with: python3 scripts/study/run_flag_study.py --label")
    return 0


if __name__ == "__main__":
    sys.exit(main())
