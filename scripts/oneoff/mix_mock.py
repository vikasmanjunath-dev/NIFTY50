"""T-262: write one plain mix report for the owner to read and mark. The figures are those of the Portfolio page. Throwaway.
Run: python3 scripts/oneoff/mix_mock.py INFY:100000 TCS:50000   (writes data/processed/mix_mock.md; holdings are not stored elsewhere)"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]


def render(d: dict) -> str:
