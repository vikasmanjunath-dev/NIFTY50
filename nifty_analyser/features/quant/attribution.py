"""Why did a stock or a mix move on a day (T-278): the market's part, the sector's part and the stock's own.

market = beta x index move; sector = what same-sector peers did beyond their own market part, on average;
own = the rest. The three add up to the move exactly, by construction. An explanation by arithmetic, not a cause."""
from __future__ import annotations

PARTS = ("market", "sector", "own")


def stock_parts(moves: dict[str, float], betas: dict[str, float], sectors: dict[str, str], market: float) -> dict[str, dict]:
    """`moves`: each stock's simple return on the day. A stock needs a move and a beta; a sector of one has no sector part."""
    have = [i for i in moves if i in betas]
    beyond = {i: moves[i] - betas[i] * market for i in have}
    out = {}
    for i in have:
        peers = [beyond[j] for j in have if j != i and sectors.get(j) == sectors.get(i)]
        sector = sum(peers) / len(peers) if peers else 0.0
        out[i] = {"total": moves[i], "market": betas[i] * market, "sector": sector, "own": beyond[i] - sector}
    return out


def mix_parts(holdings: dict[str, float], parts: dict[str, dict]) -> dict | None:
    """Money-weighted over the holdings that have parts; None if none do."""
    used = {i: v for i, v in holdings.items() if i in parts and v > 0}
    money = sum(used.values())
    if not money:
        return None
    out = {k: sum(v * parts[i][k] for i, v in used.items()) / money for k in ("total", *PARTS)}
    return out | {"rupees": {k: out[k] * money for k in ("total", *PARTS)}, "covers": money / sum(holdings.values())}
