"""Wording and number guard for intraday screens (T-198, R-18, D-013, KR8.6).

No intraday statistic is shown without its sample size and interval, and no user-facing text uses advice words (buy, sell, target, stop loss,
recommend, tip, guaranteed, sure shot, entry, exit signal). Server code formats statistics with `stat`, tests scan front-end strings with `banned`."""
from __future__ import annotations

import re

ADVICE = ("buy", "sell", "target", "stop loss", "stop-loss", "stoploss", "recommend", "tip", "tips", "guaranteed", "sure shot", "sure-shot", "profit booking", "go long", "go short")
_PATTERN = re.compile(r"(?<![A-Za-z_])(" + "|".join(re.escape(w) for w in sorted(ADVICE, key=len, reverse=True)) + r")(?![A-Za-z_])", re.I)


def banned(text: str) -> list[str]:
    """Advice words found in `text` (whole words, any case)."""
    return sorted({m.group(1).lower() for m in _PATTERN.finditer(text)})


_STRING = re.compile(r"""(["'`])((?:\\.|(?!\1).)*)\1""")


def js_strings(source: str) -> str:
    """All quoted string literals of a JavaScript file, joined: the text a user can read."""
    return " ".join(m[1] for m in _STRING.findall(source))


def stat(value: float, n: int, low: float, high: float, unit: str = "", digits: int = 2) -> str:
    """'0.62 (80% interval 0.55 to 0.68, n=412)'. Refuses a missing n or an interval that does not contain the value."""
    if n is None or int(n) <= 0:
        raise ValueError("a statistic needs its sample size n")
    if low is None or high is None or not (low <= value <= high):
        raise ValueError("a statistic needs an interval that contains the value")
    f = f"{{:.{digits}f}}"
    return f"{f.format(value)}{unit} (interval {f.format(low)}{unit} to {f.format(high)}{unit}, n={int(n)})"
