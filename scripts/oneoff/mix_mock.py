"""T-262: write one plain mix report for the owner to read and mark. The figures are those of the Portfolio page. Throwaway.
Run: python3 scripts/oneoff/mix_mock.py INFY:100000 TCS:50000   (writes data/processed/mix_mock.md; holdings are not stored elsewhere)"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def render(d: dict) -> str:
    lines = [f"# Mix report, prices to {d['data_date']}", "", "Read it once. In TRACKER.md note which lines you used and which you did not.", "",
             f"- Money: Rs {d['total']:,.0f}", f"- Expected volatility (yearly): {d['volatility']:.1%} (usual for this mix {d['usual_volatility']:.1%})",
             f"- Typical {d['horizon']}-day swing: Rs {d['typical_move']:,.0f}", f"- Rough 1-in-10 swing: Rs {d['large_move']:,.0f}",
             "", "| Stock | Share of money | Share of risk |", "|---|---|---|"]
    lines += [f"| {p['symbol']} | {p['weight']:.0%} | {p['risk_share']:.0%} |" for p in d["parts"]]
    return "\n".join(lines) + "\n"


def main(args: list[str]) -> int:
    from fastapi.testclient import TestClient
    from serve import build_context

    from nifty_analyser.config import DATA_PROCESSED_DIR
    from nifty_analyser.ops.api import create_app
    from nifty_analyser.ops.web import attach_web

    ctx, psi, metrics = build_context()
    client = TestClient(attach_web(create_app(ctx, psi, metrics), ctx), base_url="http://127.0.0.1")
    holdings = ",".join(f"NSE:{a.replace('=', ':')}" for a in args)
    r = client.post("/api/portfolio", json={"holdings": holdings}, headers={"X-Requested-With": "nifty-web"})
    if r.status_code != 200 or r.json().get("status") != "OK":
        print("no report:", r.json().get("detail") or r.json().get("status"))
        return 1
    out = DATA_PROCESSED_DIR / "mix_mock.md"
    out.write_text(render(r.json()))
    print(out)
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main(sys.argv[1:]) if sys.argv[1:] else (print(__doc__) or 2))
