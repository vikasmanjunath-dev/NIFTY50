"""Tests for fundamentals ingestion (nifty_analyser/data/fundamentals.py).

Uses synthetic XBRL fragments mirroring NSE's real IND-AS taxonomy structure
(including the dual-context "quarterly vs. cumulative" pattern that was
investigated and empirically resolved before writing any extraction code --
see the module docstring in fundamentals.py for the full story).
"""
from __future__ import annotations

import json

import pandas as pd
import pytest

from nifty_analyser.data import fundamentals as fundamentals_module

from nifty_analyser.data.fundamentals import (
    _select_first_matching_tag,
    _select_quarterly_value,
)


def _xbrl_fragment(tag: str, quarterly_value: float, cumulative_value: float) -> str:
    return (
        f'<in-bse-fin:{tag} contextRef="OneD" unitRef="INR" decimals="-7">'
        f'{quarterly_value}</in-bse-fin:{tag}>'
        f'<in-bse-fin:{tag} contextRef="FourD" unitRef="INR" decimals="-7">'
        f'{cumulative_value}</in-bse-fin:{tag}>'
    )


def test_selects_smaller_magnitude_as_quarterly_value():
    xml = _xbrl_fragment("RevenueFromOperations", 2438650000000.00, 7155630000000.00)
    value = _select_quarterly_value(xml, "in-bse-fin:RevenueFromOperations")
    assert value == pytest.approx(2438650000000.00)


def test_handles_single_context_tag():
    xml = '<in-bse-fin:EPS contextRef="OneD" unitRef="INR">13.70</in-bse-fin:EPS>'
    value = _select_quarterly_value(xml, "in-bse-fin:EPS")
    assert value == pytest.approx(13.70)


def test_returns_none_when_tag_absent():
    xml = '<in-bse-fin:SomeOtherTag contextRef="OneD">1.0</in-bse-fin:SomeOtherTag>'
    value = _select_quarterly_value(xml, "in-bse-fin:RevenueFromOperations")
    assert value is None


def test_negative_values_compared_by_absolute_magnitude():
    """A loss-making quarter inside a cumulative-positive year: quarterly value
    can be negative but must still be selected over the (larger-magnitude)
    cumulative figure by absolute value, not raw sign.
    """
    xml = _xbrl_fragment("ProfitLossForPeriod", -500.0, 3000.0)
    value = _select_quarterly_value(xml, "in-bse-fin:ProfitLossForPeriod")
    assert value == pytest.approx(-500.0)


def test_malformed_numeric_text_is_skipped_not_crash():
    xml = (
        '<in-bse-fin:EPS contextRef="OneD">NA</in-bse-fin:EPS>'
        '<in-bse-fin:EPS contextRef="FourD">45.0</in-bse-fin:EPS>'
    )
    value = _select_quarterly_value(xml, "in-bse-fin:EPS")
    assert value == pytest.approx(45.0)


def test_falls_back_to_banking_taxonomy_tag_when_general_tag_absent():
    """Regression test for a real, systematic bug found in the full-universe
    backfill: every single banking stock (ICICIBANK, SBIN, KOTAKBANK,
    AXISBANK, INDUSINDBK) returned zero usable data because banks file under
    different XBRL tag names within the same in-bse-fin namespace. Confirmed
    directly against ICICI Bank's real filing: revenue -> InterestEarned,
    profit -> ProfitLossForThePeriod (note "ForThePeriod", not "ForPeriod"),
    eps -> BasicEarningsPerShareBeforeExtraordinaryItems.
    """
    xml = _xbrl_fragment("InterestEarned", 426067200000.00, 1595159200000.00)
    value = _select_first_matching_tag(
        xml, ["in-bse-fin:RevenueFromOperations", "in-bse-fin:InterestEarned"]
    )
    assert value == pytest.approx(426067200000.00)


def test_general_taxonomy_tag_preferred_when_both_present():
    xml = _xbrl_fragment("RevenueFromOperations", 100.0, 400.0)
    value = _select_first_matching_tag(
        xml, ["in-bse-fin:RevenueFromOperations", "in-bse-fin:InterestEarned"]
    )
    assert value == pytest.approx(100.0)


def test_none_when_neither_candidate_tag_present():
    xml = '<in-bse-fin:SomeUnrelatedTag contextRef="OneD">1.0</in-bse-fin:SomeUnrelatedTag>'
    value = _select_first_matching_tag(
        xml, ["in-bse-fin:RevenueFromOperations", "in-bse-fin:InterestEarned"]
    )
    assert value is None


def test_symbol_with_ampersand_is_url_encoded(monkeypatch):
    """Regression test for a real bug found in the full-universe backfill:
    NSE:M&M returned zero filings because the raw "&" in the symbol was
    parsed as a query-string separator, silently corrupting the request URL.
    """
    import nifty_analyser.data.fundamentals as fundamentals_module

    captured_urls = []

    def _fake_http_get(url, max_retries=3):
        captured_urls.append(url)
        return b"[]"

    monkeypatch.setattr(fundamentals_module, "_http_get", _fake_http_get)
    fundamentals_module.fetch_financial_results_list("M&M")

    assert len(captured_urls) == 1
    assert "M&M" not in captured_urls[0]  # must be encoded, not raw
    assert "symbol=M%26M" in captured_urls[0]


def test_cross_validation_flags_mismatch(monkeypatch):
    """End-to-end safety-net test: if our extracted EPS disagrees materially
    with an independently-sourced (mocked) yfinance figure for the same
    quarter, the row must be demoted to WARN, not silently trusted.
    """
    import nifty_analyser.data.fundamentals as fundamentals_module

    class _FakeTicker:
        def __init__(self, *_a, **_k):
            pass

        @property
        def quarterly_income_stmt(self):
            return pd.DataFrame(
                {pd.Timestamp("2024-12-31"): [13.70]}, index=["Basic EPS"]
            )

    monkeypatch.setattr(fundamentals_module.yf if hasattr(fundamentals_module, "yf") else __import__("yfinance"), "Ticker", _FakeTicker, raising=False)

    fundamentals = pd.DataFrame(
        {
            "instrument_id": ["NSE:RELIANCE"],
            "event_time": [pd.Timestamp("2024-12-31", tz="Asia/Kolkata")],
            "eps_basic": [99.0],  # deliberately wrong vs. the mocked 13.70
            "quality_flag": ["PASS"],
            "missing_reason": [None],
        }
    )
    from nifty_analyser.data.instrument_master import get_instrument

    result = fundamentals_module.cross_validate_eps_against_yfinance(
        fundamentals, get_instrument("NSE:RELIANCE")
    )
    assert result.iloc[0]["quality_flag"] == "WARN"
    assert "MISMATCH" in result.iloc[0]["yf_cross_check"]


def test_cross_validation_nan_yfinance_value_is_not_a_mismatch(monkeypatch):
    """Regression test for a real bug found in the full-universe backfill: the
    matched date can exist in yfinance's data while its *value* is itself NaN
    (that line item wasn't populated that quarter) -- this must be treated as
    "nothing to compare", not spuriously reported as a MISMATCH against NaN.
    """
    import nifty_analyser.data.fundamentals as fundamentals_module
    import numpy as np

    class _FakeTicker:
        def __init__(self, *_a, **_k):
            pass

        @property
        def quarterly_income_stmt(self):
            return pd.DataFrame(
                {pd.Timestamp("2024-12-31"): [np.nan]}, index=["Basic EPS"]
            )

    monkeypatch.setattr(__import__("yfinance"), "Ticker", _FakeTicker, raising=False)

    fundamentals = pd.DataFrame(
        {
            "instrument_id": ["NSE:RELIANCE"],
            "event_time": [pd.Timestamp("2024-12-31", tz="Asia/Kolkata")],
            "eps_basic": [13.70],
            "quality_flag": ["PASS"],
            "missing_reason": [None],
        }
    )
    from nifty_analyser.data.instrument_master import get_instrument

    result = fundamentals_module.cross_validate_eps_against_yfinance(
        fundamentals, get_instrument("NSE:RELIANCE")
    )
    assert result.iloc[0]["quality_flag"] == "PASS"  # must NOT be demoted to WARN
    assert result.iloc[0]["yf_cross_check"] == "no_overlap"


def test_cross_validation_passes_matching_value(monkeypatch):
    import nifty_analyser.data.fundamentals as fundamentals_module

    class _FakeTicker:
        def __init__(self, *_a, **_k):
            pass

        @property
        def quarterly_income_stmt(self):
            return pd.DataFrame(
                {pd.Timestamp("2024-12-31"): [13.70]}, index=["Basic EPS"]
            )

    monkeypatch.setattr(__import__("yfinance"), "Ticker", _FakeTicker, raising=False)

    fundamentals = pd.DataFrame(
        {
            "instrument_id": ["NSE:RELIANCE"],
            "event_time": [pd.Timestamp("2024-12-31", tz="Asia/Kolkata")],
            "eps_basic": [13.75],  # within tolerance of 13.70
            "quality_flag": ["PASS"],
            "missing_reason": [None],
        }
    )
    from nifty_analyser.data.instrument_master import get_instrument

    result = fundamentals_module.cross_validate_eps_against_yfinance(
        fundamentals, get_instrument("NSE:RELIANCE")
    )
    assert result.iloc[0]["quality_flag"] == "PASS"
    assert result.iloc[0]["yf_cross_check"] == "MATCH"


def test_current_quarter_context_and_new_namespace_are_read():
    xml = ('<in-capmkt:RevenueFromOperations contextRef="FourD">5</in-capmkt:RevenueFromOperations>'
           '<in-capmkt:RevenueFromOperations contextRef="OneD">9</in-capmkt:RevenueFromOperations>')
    assert fundamentals_module._select_first_matching_tag(xml, ["in-bse-fin:RevenueFromOperations"]) == 9


def test_new_quarters_skip_what_is_on_file_and_keep_the_first_filing(monkeypatch):
    def row(quarter, filed, basis="Consolidated"):
        return {"type": "Integrated Filing- Financials", "consolidated": basis, "qe_Date": quarter,
                "broadcast_Date": filed, "xbrl": "https://x/a.xml"}

    listing = {"data": [row("31-MAR-2026", "10-Apr-2026 10:00:00"), row("31-MAR-2026", "20-Apr-2026 10:00:00"),
                        row("30-JUN-2026", "10-Jul-2026 10:00:00"), row("30-JUN-2026", "10-Jul-2026 10:00:00", "Standalone")]}
    monkeypatch.setattr(fundamentals_module, "_http_get", lambda url, max_retries=3: json.dumps(listing).encode())
    monkeypatch.setattr(fundamentals_module, "parse_xbrl_facts",
                        lambda url, quarter_end=None: {"revenue": 1.0, "profit": 1.0, "eps_basic": 1.0})
    monkeypatch.setattr(fundamentals_module.time, "sleep", lambda s: None)
    got = fundamentals_module.ingest_new_quarters("NSE:TCS", {pd.Timestamp("2026-06-30")})
    assert len(got) == 1 and str(got.available_time.iloc[0])[:10] == "2026-04-10"


def test_insurer_lakh_figures_are_loaded_as_rupees(tmp_path, monkeypatch):
    from nifty_analyser.data import store
    row = {c: None for c in store._FUND_COLS}
    row.update(instrument_id="NSE:SBILIFE", event_time=pd.Timestamp("2024-12-31", tz="Asia/Kolkata"),
               available_time=pd.Timestamp("2025-01-20", tz="Asia/Kolkata"), quality_flag="PASS",
               revenue=2482754.0, profit=55082.0, eps_basic=5.5)
    pd.DataFrame([row]).to_parquet(tmp_path / "insurance_fundamentals_nifty50.parquet")
    monkeypatch.setattr(store, "DATA_RAW_DIR", tmp_path)
    got = store.load_combined_fundamentals().iloc[0]
    assert got.revenue == pytest.approx(248275400000.0) and got.eps_basic == 5.5


def test_loaded_times_have_one_resolution_whatever_the_file_used():
    from nifty_analyser.data import store
    frame = pd.DataFrame({c: pd.to_datetime(["2026-01-02"]).tz_localize("Asia/Kolkata").as_unit("us")
                          for c in ("event_time", "available_time")})
    got = store._to_ist(frame)
    assert {str(got[c].dtype) for c in got} == {"datetime64[ns, Asia/Kolkata]"}


def test_a_six_month_figure_named_as_the_quarter_is_not_read():
    def context(name, start, end, extra=""):
        return f'<xbrli:context id="{name}"><p>{extra}<xbrli:startDate>{start}</xbrli:startDate><xbrli:endDate>{end}</xbrli:endDate></p></xbrli:context>'

    quarter = pd.Timestamp("2026-09-30")
    bad = context("OneD", "2026-04-01", "2026-09-30") + context("Seg", "2026-07-01", "2026-09-30", "explicitMember")
    assert fundamentals_module.quarter_contexts(bad, quarter) == set()
    good = context("OneD", "2026-07-01", "2026-09-30") + context("FourD", "2026-04-01", "2026-09-30")
    assert fundamentals_module.quarter_contexts(good, quarter) == {"OneD"}
    assert fundamentals_module.quarter_contexts("<a/>", quarter) is None


def test_year_on_year_features_compare_the_same_quarter_even_with_a_gap():
    from nifty_analyser.features.fundamentals import add_fundamental_ratios
    ends = ["2024-03-31", "2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30"]     # June 2024 is missing
    frame = pd.DataFrame({"instrument_id": "NSE:X", "event_time": pd.to_datetime(ends).tz_localize("Asia/Kolkata"),
                          "revenue": [100.0, 1.0, 1.0, 110.0, 120.0], "profit": 1.0, "eps_basic": 1.0})
    got = add_fundamental_ratios(frame)
    assert got.revenue_growth_yoy.iloc[3] == pytest.approx(0.10) and pd.isna(got.revenue_growth_yoy.iloc[4])


def test_filings_are_fetched_only_from_the_exchange():
    from nifty_analyser.data.fundamentals import nse_url
    assert nse_url("https://nsearchives.nseindia.com/corporate/x.xml")
    assert nse_url("https://nsearchives.nseindia.in/corporate/x.xml")          # the older filings' host
    for bad in ("file:///etc/passwd", "http://nsearchives.nseindia.com/x.xml", "https://nseindia.com.evil.test/x.xml"):
        with pytest.raises(ValueError):
            nse_url(bad)


def test_older_filings_date_their_main_periods_in_facts_not_contexts():
    from nifty_analyser.data.fundamentals import quarter_contexts

    def fact(edge, context, date):
        return f'<in-bse-fin:DateOf{edge}OfReportingPeriod contextRef="{context}">{date}</in-bse-fin:DateOf{edge}OfReportingPeriod>'

    xml = ('<xbrli:context id="Segment1D"><xbrli:period><xbrli:startDate>2019-07-01</xbrli:startDate>'
           '<xbrli:endDate>2019-09-30</xbrli:endDate></xbrli:period><x:explicitMember>aMember</x:explicitMember></xbrli:context>'
           + fact("Start", "OneD", "2019-07-01") + fact("End", "OneD", "2019-09-30")
           + fact("Start", "FourD", "2019-04-01") + fact("End", "FourD", "2019-09-30"))
    assert quarter_contexts(xml, pd.Timestamp("2019-09-30")) == {"OneD"}
