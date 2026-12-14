"""Fundamentals ingestion (Blueprint §2.4) — NSE's own XBRL quarterly filings.

Closes Phase 2's last data-source gap. yfinance's fundamental history for
Indian stocks is far too sparse to be useful (3-5 quarters only, checked
directly during development) -- NSE's own `corporates-financial-results` API
is the real source: it lists every quarterly filing with an exact
``broadCastDate``/``filingDate`` timestamp (to the second) and a link to the
filing's raw XBRL, which contains standard IND-AS-taxonomy-tagged figures
(Revenue, Profit, EPS, ...).

THE HARD PART, investigated before writing a line of extraction code: a
single company's XBRL filing contains the SAME tag (e.g.
``RevenueFromOperations``) under *multiple* ``contextRef`` values whose raw
period dates can be identical in the XML even though one represents the
single quarter and another represents the year-to-date cumulative figure --
there is no way to tell them apart from the context's own dates alone in at
least some filers' XBRL. This was resolved empirically, not assumed: fetched
Reliance's Q3-FY25 *Consolidated* filing (a case with an independently
plausible, well-known-order-of-magnitude quarterly revenue) and confirmed the
*smaller* of the two candidate context values matches the real quarterly
figure, while the larger matches roughly the multi-quarter cumulative. That
"smallest value per tag" heuristic is what ``_select_quarterly_value`` uses.

BECAUSE this heuristic is not logically guaranteed to hold for every company
in every quarter (e.g. a quarter with an unusual loss inside a
cumulatively-positive year could invert it), every extracted quarterly EPS
value is cross-checked against yfinance's own (short but independently
sourced) quarterly EPS history wherever the two overlap, and flagged
WARN/FAIL rather than silently trusted when they disagree beyond a tolerance
-- turning the residual extraction risk into something measured and visible,
not hidden.
"""
from __future__ import annotations

import json
import logging
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import pandas as pd

from nifty_analyser.data.instrument_master import Instrument, get_instrument
from nifty_analyser.data.schemas import QualityFlag
from nifty_analyser.data.timestamps import to_ist

logger = logging.getLogger(__name__)

SOURCE_ID = "nse_xbrl_financial_results"
_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
}
_LIST_URL = "https://www.nseindia.com/api/corporates-financial-results?index=equities&symbol={symbol}&period=Quarterly"

# Since the quarter ending December 2024 results are published as "Integrated Filing - Financials" (B-63);
# the list above stops there. Same tag names, under the in-capmkt namespace.
_INTEGRATED_URL = ("https://www.nseindia.com/api/integrated-filing-results?index=equities&period=Quarterly"
                   "&symbol={symbol}&size=100")
_NAMESPACES = ("in-bse-fin", "in-capmkt")
# The life insurers' earlier PDF figures are the company alone, so their later ones must be too.
STANDALONE_FILERS = ("SBILIFE", "HDFCLIFE")

# IND-AS XBRL tag names for the four fields the blueprint's fundamental-feature
# table calls out (§2.4): revenue, profit, EPS. Debt/Equity and ROE are
# deliberately NOT extracted from XBRL in this first pass -- a spot check
# found the `DebtEquityRatio` tag populated as an untrustworthy 0.00 for a
# real company with genuine debt, i.e. that specific tag is not reliably
# filled across issuers, so it is left out rather than shipped silently wrong.
#
# Banks file under a DIFFERENT set of tag names within the same `in-bse-fin`
# namespace (confirmed directly against ICICI Bank's real filing after every
# non-financial-sector tag came back empty for every single banking stock in
# the full-universe backfill -- a systematic, not random, failure pattern).
# Each field therefore lists candidate tags in priority order; the first one
# present in a given filing wins. Insurers (SBILIFE, HDFCLIFE) returned "no
# filings found" entirely rather than a taxonomy mismatch and are a separate,
# still-open gap -- see TRACKER.md.
_TAGS = {
    "revenue": [
        "in-bse-fin:RevenueFromOperations",
        "in-bse-fin:InterestEarned",  # banking taxonomy
        "in-bse-fin:NetPremiumIncome",  # life insurers
    ],
    "profit": [
        "in-bse-fin:ProfitLossForPeriod",
        "in-bse-fin:ProfitLossForThePeriod",  # banking taxonomy (note "ForThePeriod")
        "in-bse-fin:ProfitLossAfterTaxAndExtraordinaryItems",  # life insurers
    ],
    "eps_basic": [
        "in-bse-fin:BasicEarningsLossPerShareFromContinuingAndDiscontinuedOperations",
        "in-bse-fin:BasicEarningsPerShareBeforeExtraordinaryItems",  # banking taxonomy
        "in-bse-fin:BasicAndDilutedEPSAfterExtraordinaryItemsNetOfTaxExpenseForThePeriodNotToBeAnnualized",  # insurers
    ],
}

FUNDAMENTALS_COLUMNS = [
    "instrument_id",
    "event_time",
    "available_time",
    "source_id",
    "revision_id",
    "quality_flag",
    "missing_reason",
    "consolidated",
    "revenue",
    "profit",
    "eps_basic",
]


def _http_get(url: str, max_retries: int = 3) -> bytes:
    last_exc: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            with urllib.request.urlopen(req, timeout=20) as resp:
                return resp.read()
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            time.sleep(1.0 * attempt)
    raise RuntimeError(f"failed to fetch {url} after {max_retries} attempts") from last_exc


def fetch_financial_results_list(symbol: str, preferred_consolidation: str = "Consolidated") -> pd.DataFrame:
    """List every quarterly filing NSE has on record for one symbol, with exact
    filing timestamps and the XBRL link, filtered to one consolidation type.

    ``preferred_consolidation`` defaults to "Consolidated" -- the more
    representative figure for a diversified conglomerate and what most
    published fundamental ratios (P/E, EPS growth) are quoted against; falls
    back to "Non-Consolidated" for the (rare, single-business) issuer that
    only files that type.
    """
    # Real bug found in the full-universe backfill: NSE:M&M's symbol contains
    # "&", which breaks the query string if not encoded (it gets parsed as an
    # extra, bogus query parameter, silently truncating/corrupting the request
    # and returning zero results). url-quote every symbol defensively.
    url = _LIST_URL.format(symbol=urllib.parse.quote(symbol, safe=""))
    raw = json.loads(_http_get(url))
    df = pd.DataFrame(raw)
    if df.empty:
        return df

    available_types = set(df["consolidated"].unique())
    consolidation = preferred_consolidation if preferred_consolidation in available_types else "Non-Consolidated"
    df = df[df["consolidated"] == consolidation].copy()

    # A majority of older records carry no real XBRL -- NOT represented as a
    # bare "-" or empty string as might be expected, but as a full URL whose
    # path ends in a lone dash (e.g. ".../corporate/xbrl/-"), confirmed
    # directly against the live API (77/130 records for a single large-cap
    # issuer). Skip anything that isn't an actual .xml link before ever
    # attempting a fetch, rather than retrying a URL that can never succeed.
    df = df[df["xbrl"].notna() & df["xbrl"].str.endswith(".xml")].copy()

    df["from_date"] = pd.to_datetime(df["fromDate"], format="%d-%b-%Y")
    df["to_date"] = pd.to_datetime(df["toDate"], format="%d-%b-%Y")
    df["filing_timestamp"] = pd.to_datetime(df["broadCastDate"], format="%d-%b-%Y %H:%M:%S")
    return df.sort_values("to_date").reset_index(drop=True)


def fetch_integrated_results_list(symbol: str) -> pd.DataFrame:
    """Integrated-filing results for one symbol: consolidated if the company files it, else standalone."""
    url = _INTEGRATED_URL.format(symbol=urllib.parse.quote(symbol, safe=""))
    df = pd.DataFrame(json.loads(_http_get(url)).get("data") or [])
    if df.empty:
        return df
    df = df[df["type"].str.contains("Financials", na=False) & df["xbrl"].str.endswith(".xml", na=False)]
    if df.empty:
        return df
    first = "Standalone" if symbol in STANDALONE_FILERS else "Consolidated"
    wanted = first if (df["consolidated"] == first).any() else {"Consolidated": "Standalone", "Standalone": "Consolidated"}[first]
    df = df[df["consolidated"] == wanted].copy()
    df["consolidated"] = "Consolidated" if wanted == "Consolidated" else "Non-Consolidated"
    df["to_date"] = pd.to_datetime(df["qe_Date"], format="%d-%b-%Y")
    stamp = df["broadcast_Date"]
    if "creation_Date" in df:                 # a revision carries no broadcast time: use when NSE created it
        stamp = stamp.fillna(df["creation_Date"])
    df["filing_timestamp"] = pd.to_datetime(stamp, format="%d-%b-%Y %H:%M:%S")
    df = df[df["filing_timestamp"].notna()]
    return df.sort_values(["to_date", "filing_timestamp"]).reset_index(drop=True)


NSE_DOMAINS = ("nseindia.com", "nseindia.in")     # filings up to 2024 are served from .in


def nse_url(url: str) -> str:
    """The filing's address comes from a web response: only the exchange's own https hosts are fetched."""
    parts = urllib.parse.urlparse(url)
    host = parts.hostname or ""
    if parts.scheme != "https" or not any(host == d or host.endswith("." + d) for d in NSE_DOMAINS):
        raise ValueError(f"not an NSE address: {url}")
    return url


def quarter_contexts(xml_text: str, quarter_end: pd.Timestamp) -> set[str] | None:
    """Ids of the company-wide contexts that really cover the three months to ``quarter_end``; None if the file
    dates none of them. Some filings name a six-month figure "OneD" (B-65), so the dates decide, not the name.
    Older filings define only their breakdown contexts and state the main periods as facts, so both are read."""
    periods, breakdowns = {}, set()
    for name, body in re.findall(r'<(?:xbrli:)?context id="([^"]+)"[^>]*>(.*?)</(?:xbrli:)?context>', xml_text, re.S):
        start, end = (re.search(rf"{edge}Date>\s*([\d-]+)", body) for edge in ("start", "end"))
        if "Member" in body:                             # a segment or other breakdown is not the company
            breakdowns.add(name)
        elif start and end:
            periods[name] = (start.group(1), end.group(1))
    stated = [dict(re.findall(rf':DateOf{edge}OfReportingPeriod\s[^>]*contextRef="([^"]+)"[^>]*>\s*(\d{{4}}-\d\d-\d\d)',
                              xml_text)) for edge in ("Start", "End")]
    for name in stated[0].keys() & stated[1].keys() - breakdowns:
        periods.setdefault(name, (stated[0][name], stated[1][name]))
    if not periods:
        return None
    return {name for name, (start, end) in periods.items()
            if pd.Timestamp(end) == quarter_end and 80 <= (pd.Timestamp(end) - pd.Timestamp(start)).days <= 100}


def _select_quarterly_value(xml_text: str, tag: str, contexts: set[str] | None = None) -> float | None:
    """Extract one tag's "this quarter, not cumulative" value.

    See module docstring: when a tag appears under multiple contextRefs, the
    smallest-magnitude value is taken as the single-quarter figure (empirically
    validated against an independently-plausible real number; cumulative
    year-to-date figures are always larger in magnitude for a profitable,
    growing line item).
    """
    pattern = rf"<{re.escape(tag)}(?![\w-])([^>]*)>([^<]*)</{re.escape(tag)}>"
    found = re.findall(pattern, xml_text)
    # "OneD" is the filing's own name for the current quarter; use it whenever it is there.
    if contexts is not None:
        found = [(a, t) for a, t in found if any(f'contextRef="{c}"' in a for c in contexts)]
    values, current = [], []
    for attrs, text in found:
        try:
            value = float(text)
        except ValueError:
            continue
        values.append(value)
        if 'contextRef="OneD"' in attrs:
            current.append(value)
    if current:
        return current[0]
    if not values:
        return None
    return min(values, key=abs)


def _select_first_matching_tag(xml_text: str, candidate_tags: list[str],
                               contexts: set[str] | None = None) -> float | None:
    for tag in candidate_tags:
        for namespace in _NAMESPACES:
            value = _select_quarterly_value(xml_text, tag.replace("in-bse-fin", namespace), contexts)
            if value is not None:
                return value
    return None


def parse_xbrl_facts(xbrl_url: str, quarter_end: pd.Timestamp | None = None) -> dict[str, float | None]:
    """The quarter's figures. With ``quarter_end``, only figures dated to those three months count."""
    xml_text = _http_get(nse_url(xbrl_url)).decode("utf-8", errors="replace")
    contexts = None if quarter_end is None else quarter_contexts(xml_text, quarter_end)
    facts = {name: _select_first_matching_tag(xml_text, tags, contexts) for name, tags in _TAGS.items()}
    if facts["revenue"] == 0 and facts["profit"] == 0:       # an empty template, not a company that sold nothing
        facts = {name: None for name in _TAGS}
    return facts


def ingest_fundamentals_for_instrument(instrument_id: str) -> pd.DataFrame:
    """Fetch every quarterly filing for one instrument, parse its XBRL, and
    point-in-time tag the result. ``available_time`` is the filing's own exact
    broadcast timestamp -- genuine point-in-time correctness, not an assumption
    (contrast with the delivery-report and macro-series adapters, which must
    assume a publication-time cutoff because NSE does not expose one).
    """
    instrument = get_instrument(instrument_id)
    return _rows_from_filings(instrument_id, fetch_financial_results_list(instrument.symbol))


def ingest_new_quarters(instrument_id: str, have: set[pd.Timestamp]) -> pd.DataFrame:
    """Integrated-filing quarters not in ``have`` (quarter-end dates, no time zone). Only the first filing of a
    quarter is kept: it is what was knowable first, and one row per quarter keeps year-on-year growth correct."""
    filings = fetch_integrated_results_list(get_instrument(instrument_id).symbol)
    if not filings.empty:
        filings = filings[~filings["to_date"].isin(have)]
    return first_usable_per_quarter(instrument_id, filings)


def first_usable_per_quarter(instrument_id: str, filings: pd.DataFrame) -> pd.DataFrame:
    """For each quarter, the earliest filing that states that quarter's own figures; later ones are not read."""
    parts = []
    for _, group in (filings.groupby("to_date") if not filings.empty else []):
        for position in range(len(group)):
            row = _rows_from_filings(instrument_id, group.iloc[[position]])
            if row["quality_flag"].iloc[0] != QualityFlag.FAIL.value:
                parts.append(row)
                break
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=FUNDAMENTALS_COLUMNS)


def _rows_from_filings(instrument_id: str, filings: pd.DataFrame) -> pd.DataFrame:
    if filings.empty:
        return pd.DataFrame(columns=FUNDAMENTALS_COLUMNS)

    rows = []
    for _, filing in filings.iterrows():
        try:
            facts = parse_xbrl_facts(filing["xbrl"], filing["to_date"])
            quality, reason = QualityFlag.PASS, None
            if all(v is None for v in facts.values()):
                quality, reason = QualityFlag.FAIL, "no target tags found in XBRL"
        except Exception as exc:  # noqa: BLE001
            logger.warning("XBRL parse failed for %s %s: %s", instrument_id, filing["xbrl"], exc)
            facts = {name: None for name in _TAGS}
            quality, reason = QualityFlag.FAIL, f"XBRL fetch/parse error: {exc}"

        rows.append(
            {
                "instrument_id": instrument_id,
                "event_time": to_ist(filing["to_date"]),
                "available_time": to_ist(filing["filing_timestamp"]),
                "source_id": SOURCE_ID,
                "revision_id": "v1",
                "quality_flag": quality.value,
                "missing_reason": reason,
                "consolidated": filing["consolidated"],
                **facts,
            }
        )
        time.sleep(0.2)

    return pd.DataFrame(rows)[FUNDAMENTALS_COLUMNS]


def cross_validate_eps_against_yfinance(
    fundamentals: pd.DataFrame, instrument: Instrument, tolerance: float = 0.25
) -> pd.DataFrame:
    """Flag WARN any quarter where our extracted EPS disagrees materially with
    yfinance's independently-sourced quarterly EPS, wherever both cover the
    same period. This is the safety net for the context-selection heuristic
    documented in the module docstring: it cannot prove every quarter is
    right, but it proves the ones it CAN check, and visibly flags the rest.
    """
    import yfinance as yf

    out = fundamentals.copy()
    try:
        qis = yf.Ticker(instrument.yahoo_ticker).quarterly_income_stmt
        if qis is None or qis.empty or "Basic EPS" not in qis.index:
            out["yf_cross_check"] = "no_yfinance_data"
            return out
        yf_eps = qis.loc["Basic EPS"]
    except Exception as exc:  # noqa: BLE001
        logger.warning("yfinance cross-check unavailable for %s: %s", instrument.instrument_id, exc)
        out["yf_cross_check"] = "yfinance_unavailable"
        return out

    out["yf_cross_check"] = "no_overlap"
    for idx, row in out.iterrows():
        period_end = pd.Timestamp(row["event_time"]).tz_localize(None).normalize()
        match = yf_eps[yf_eps.index.normalize() == period_end]
        if len(match) == 0 or pd.isna(row["eps_basic"]) or row["eps_basic"] is None:
            continue
        # Real bug found in the full-universe backfill: the date can match
        # while yfinance's own value for that date is itself NaN (that line
        # item just wasn't populated that quarter). Comparing against NaN
        # silently fails the `<= tolerance` check and was being misreported
        # as a genuine MISMATCH -- must be treated as "nothing to compare".
        if pd.isna(match.iloc[0]):
            continue
        yf_value = float(match.iloc[0])
        our_value = float(row["eps_basic"])
        if yf_value == 0:
            continue
        relative_diff = abs(our_value - yf_value) / abs(yf_value)
        if relative_diff <= tolerance:
            out.at[idx, "yf_cross_check"] = "MATCH"
        else:
            out.at[idx, "yf_cross_check"] = f"MISMATCH (ours={our_value}, yfinance={yf_value})"
            out.at[idx, "quality_flag"] = QualityFlag.WARN.value
            out.at[idx, "missing_reason"] = "EPS disagrees with yfinance beyond tolerance"
    return out
