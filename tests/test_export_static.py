import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from export_static import public_system
from appsource import app_source


def test_hosted_snapshot_omits_owner_activity():
    out = public_system({"recent": [{"kind": "refresh", "time": "t"}], "audit_entries": 9, "audit_ok": True, "runs": [{"started": "t"}]})
    assert out == {"public": True, "recent": [], "audit_entries": 0, "audit_ok": True, "runs": []}


def test_ledger_anchor_matches_the_tail_and_exposes_only_hashes(tmp_path):
    from export_static import ledger_anchor

    from nifty_analyser.ops.audit import AuditLog

    log = AuditLog(tmp_path / "vol_ledger.jsonl")
    log.append("vol_forecast", {"secret": 1})
    last = log.append("vol_forecast", {"secret": 2})
    (tmp_path / "paper_ledger.jsonl").write_text("")
    assert ledger_anchor(tmp_path) == {"vol_ledger": {"seq": 2, "hash": last["hash"], "chain_ok": True}}


def test_published_app_has_no_local_only_instructions():
    from export_static import APP_EDITS


    app = app_source()
    for old, new in APP_EDITS:
        assert old in app, old
        app = app.replace(old, new)
    # the pre-open states are never reached on the hosted copy, which publishes LOCAL_ONLY
    left = [line for line in app.splitlines() if ("scripts/" in line or "serve.py" in line) and "NOT_RUN" not in line]
    assert left == [], left


def test_public_copy_has_404_robots_and_share_tags(tmp_path):
    from export_static import HEAD_TAGS, SITE, public_extras
    public_extras(tmp_path)
    assert 'href="/"' in (tmp_path / "404.html").read_text()
    assert (tmp_path / "robots.txt").read_text().startswith("User-agent")
    assert f'rel="canonical" href="{SITE}/"' in HEAD_TAGS


def test_small_filings_file_holds_at_least_what_the_shim_asks_of_it():
    from export_static import RECENT_PER_COMPANY, ROOT
    shim = (ROOT / "scripts" / "static_shim.js").read_text()
    assert f'<= {RECENT_PER_COMPANY};' in shim and 'read("filings_recent")' in shim


def test_the_public_copy_drops_the_nifty_500_link_and_has_no_500_data():
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("export_static", Path(__file__).resolve().parents[1] / "scripts" / "export_static.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    app = app_source()
    published = app
    for old, new in module.APP_EDITS:
        published = published.replace(old, new)
    assert 'href: "#/markets"' in app and 'href: "#/markets"' not in published
    assert not [p for p in ("m500_days", "m500_breadth", "m500_forecast") if p in Path(module.__file__).read_text().split("APP_EDITS")[0]]


def test_the_public_copy_has_no_intraday_page_file_or_cache_entry_or_import(tmp_path):
    """T-201: nothing intraday ships. The module is a lazy import, left out of the copy, and the offline cache does not ask for it."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("export_static", Path(__file__).resolve().parents[1] / "scripts" / "export_static.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.copy_web(tmp_path / "static")
    assert not (tmp_path / "static" / "intraday.js").exists() and not (tmp_path / "static" / "size.js").exists()
    web = Path(module.WEB_DIR)
    assert 'from "./intraday.js"' not in app_source()                 # a static import would break the whole public app
    sw = (web / "sw.js").read_text()
    assert '"/static/intraday.js", ' in sw                                              # the local copy caches it; the export strips exactly this text
    src = Path(module.__file__).read_text()
    assert '"/static/intraday.js", ' in src and not any(w in src.split("def main")[1] for w in ("i500", "/api/i500", "intraday_states"))   # no intraday API is ever fetched for the export


def test_step_times_are_not_published():
    assert public_system({"budget": {"runs": 2, "steps_p95": {"macro": 1.0}}}).get("budget") is None
