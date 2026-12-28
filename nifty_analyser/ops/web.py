"""Read-only JSON for the web app, plus the static files. All data comes from files the pipeline already writes.
Forecasts are withheld while the kill switch is tripped or when they are stale. Page methods are in ops/routes/."""
import logging
import threading
from datetime import date
from pathlib import Path
from urllib.parse import quote

import pandas as pd
from fastapi import Body, FastAPI, Header, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pyarrow import ArrowInvalid

from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, REPORTS_DIR
from nifty_analyser.data.ingest import cache_path, load_cached
from nifty_analyser.data.instrument_master import NIFTY50, get_instrument
from nifty_analyser.ops import about, company, dividends, decision_journal, filing_tags, holiday_file, holdings, journal_grade, renames, result_notice, thresholds, tradebook, usage, wipe
from nifty_analyser.ops.listing import names
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.intraday_api import Intraday500
from nifty_analyser.ops.market500 import Market500
from nifty_analyser.ops.refresh import Refresher
from nifty_analyser.desk import Store
from nifty_analyser.ops.desk_api import attach_desk
from nifty_analyser.ops.routes.browse import BrowsePages
from nifty_analyser.ops.routes.common import DISCLAIMER, _csv, _json, current_symbol, withheld  # noqa: F401  (imported from here elsewhere)
from nifty_analyser.ops.routes.record import RecordPages, week_review  # noqa: F401
from nifty_analyser.ops.routes.stock import StockPages, overnight_gaps, price_notes  # noqa: F401
from nifty_analyser.ops.routes.system import SystemPages
from nifty_analyser.ops.routes.today import TodayPages
from nifty_analyser.ops.runlog import budget_report, recent_runs

WEB_DIR = Path(__file__).resolve().parents[1] / "web"


class WebData(TodayPages, StockPages, BrowsePages, RecordPages, SystemPages):
    def __init__(self, ctx, processed=DATA_PROCESSED_DIR, raw=DATA_RAW_DIR, reports=REPORTS_DIR):
        self.ctx, self.processed, self.raw, self.reports = ctx, Path(processed), Path(raw), Path(reports)
        self._cache: dict = {}

    def _parquet(self, name):
        path = self.raw / name
        if not path.exists():
            return None
        stamp = path.stat().st_mtime
        if self._cache.get(name, (None,))[0] != stamp:
            try:
                self._cache[name] = (stamp, pd.read_parquet(path))
            except Exception:  # noqa: BLE001  (a refresh may be rewriting it: keep serving the last good copy)
                return self._cache[name][1] if name in self._cache else None
        return self._cache[name][1]

    def _bars(self, iid: str) -> pd.DataFrame:
        stamp = cache_path(iid).stat().st_mtime if cache_path(iid).exists() else None
        if self._cache.get(("bars", iid), (None,))[0] != stamp or stamp is None:
            self._cache[("bars", iid)] = (stamp, load_cached(iid))
        return self._cache[("bars", iid)][1]

    # Moved page methods reach price files through these, so the names are looked up in this module.
    def _path(self, iid: str) -> Path:
        return cache_path(iid)

    def _load(self, iid: str) -> pd.DataFrame:
        return load_cached(iid)

    def _ledger(self) -> list[dict]:
        path = self.processed / "vol_ledger.jsonl"
        if not path.exists():
            return []
        stamp = (path.stat().st_mtime_ns, path.stat().st_size)
        if self._cache.get("ledger", (None,))[0] != stamp:
            self._cache["ledger"] = (stamp, AuditLog(path).read())
        return self._cache["ledger"][1]

    def forecasts(self):
        """(status, {horizon: block}); blocks are empty unless status is OK."""
        latest = _json(self.processed / "volatility_latest.json")
        if self.ctx.killswitch.manual().get("tripped"):
            return "HALTED", {}
        if not latest:
            return "NO_DATA", {}
        age = (self.ctx.now_fn().date() - date.fromisoformat(max(b["data_date"] for b in latest.values()))).days
        return ("STALE", {}) if age > self.ctx.stale_days else ("OK", latest)

    def results(self) -> pd.DataFrame:
        return company.results_table([(self._parquet("fundamentals_nifty50.parquet"), 1.0),
                                      (self._parquet("insurance_fundamentals_nifty50.parquet"), 1e5)], self.ctx.now_fn())

    def flows(self) -> list[dict]:
        return company.flow_summary({"Foreign institutions": self._parquet("fii_flow_nifty50.parquet"),
                                     "Domestic institutions": self._parquet("dii_flow_nifty50.parquet")}, self.ctx.now_fn())

    def _classifier(self):
        if "classifier" not in self._cache:
            self._cache["classifier"] = filing_tags.load(self.processed)
        return self._cache["classifier"]

    def system(self):
        health = self.ctx.killswitch.effective(self.ctx.health_fn()).to_dict()
        ok, _ = self.ctx.audit.verify()
        ledgers = {}
        for name in ("vol_ledger", "paper_ledger", "paper_ledger_blend"):
            path = self.processed / f"{name}.jsonl"
            ledgers[name] = sum(1 for line in path.read_text().splitlines() if line.strip()) if path.exists() else 0
        return {"health": health, "model_version": self.ctx.version, "audit_ok": ok, "audit_entries": len(self.ctx.audit.read()),
                "ledger_entries": ledgers, "forecast_status": self.forecasts()[0], "scorecard": self.scorecard(), "runs": recent_runs(self.processed / "refresh_runs.jsonl", 14), "budget": budget_report(self.processed / "refresh_runs.jsonl"), "missed": self.missed(),
                "recent": [{"time": e["ts"][:19], "kind": e["kind"]} for e in self.ctx.audit.read()[-10:]][::-1],
                "sources": self.freshness(), "anomalies": self.price_oddities()}


def warm_up(data: WebData) -> threading.Thread:
    """Load prices for the scorecard in the background so the first System page is not slow."""
    def run():
        try:
            data.scorecard()
        except Exception:  # noqa: BLE001  (the page itself will report the problem)
            pass
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


LOCAL_HOSTS = ["127.0.0.1", "localhost", "[::1]"]


def current_symbol(instrument_id: str) -> str:
    """The ticker the company trades under now (ids keep the old one: TATAMOTORS is TMPV), as on every other page (B-51)."""
    try:
        return get_instrument(instrument_id).symbol
    except KeyError:
        return instrument_id.split(":")[-1]


# Page names the app serves after "#/": a plain path such as /system is sent there instead of failing (B-49).
PAGES = ("watch", "desk", "markets", "today", "summary", "preopen", "meetings", "guide", "record", "review", "calendar", "filings", "ask", "model", "system", "portfolio", "compare", "report", "trades", "limits", "journal", "history500", "week500")
PAGES_WITH_ARGUMENT = ("desk", "stock", "sector", "compare", "m500", "sheet")


def attach_web(app: FastAPI, ctx, data: WebData | None = None, refresher: Refresher | None = None, hosts=LOCAL_HOSTS,
               market500: Market500 | None = None, intraday: Intraday500 | None = None,
               desk_store: Store | None = None) -> FastAPI:
    data, refresher = data or WebData(ctx), refresher or Refresher()
    # Rejects requests that reach the server under another site's name (DNS rebinding).
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(hosts))

    @app.exception_handler(ArrowInvalid)        # a damaged or half-copied data file: say what to do, not "Internal Server Error"
    def damaged(request, exc):
        logging.getLogger(__name__).warning("unreadable data file on %s: %s", request.url.path, exc)
        return JSONResponse({"detail": "A stored data file is damaged. Run scripts/daily_refresh.py to build it again."}, status_code=503)

    def refresh(x_requested_with: str | None = Header(None), origin: str | None = Header(None), host: str = Header("")):
        # A custom header cannot be sent cross-site without a CORS preflight, which this server never grants.
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "refresh can only be started from the app itself")
        if not refresher.start():
            raise HTTPException(409, "a refresh is already running")
        ctx.audit.append("refresh", {"source": "web"})
        return refresher.state

    def opened(x_requested_with: str | None = Header(None)):
        if x_requested_with != "nifty-web":
            raise HTTPException(403, "only the app itself is counted")
        usage.count(data.processed / "usage.json", str(ctx.now_fn().date()))
        return {}

    app.post("/api/opened")(opened)

    def wipe_personal(x_requested_with: str | None = Header(None), origin: str | None = Header(None), host: str = Header("")):
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "data can only be removed from the app itself")
        return wipe.wipe(data.processed)

    app.post("/api/wipe")(wipe_personal)
    def parse_holdings(text: str = Body(..., embed=True)):
        if len(text) > holdings.MAX_BYTES:
            raise HTTPException(413, "that file is too large for a holdings list")
        read = _json(data.raw / "corporate_actions.json")
        actions = read or []
        if isinstance(actions, dict):
            actions = next((v for v in actions.values() if isinstance(v, list)), [])
        return {**holdings.parse(text, *holdings.lookup_tables(NIFTY50, actions), holdings.etf_codes(data.raw / "etf_list.csv")), "actions_missing": read is None}

    app.post("/api/holdings/parse")(parse_holdings)

    def portfolio_risk(holdings: str = Body(...), horizon: int = Body(5), x_requested_with: str | None = Header(None),
                       origin: str | None = Header(None), host: str = Header("")):
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "only the app itself may send holdings")
        return data.portfolio(holdings, horizon)

    def trade_book(text: str | None = Body(None), texts: list[str] | None = Body(None)):   # local only: the static copy has no server, and nothing is stored
        files = texts if texts is not None else [] if text is None else [text]
        if len(files) > tradebook.MAX_FILES or any(len(t) > tradebook.MAX_BYTES for t in files) or sum(map(len, files)) > tradebook.MAX_TOTAL_BYTES:
            raise HTTPException(413, "too much for a trade book: up to 20 files, 2 MB each and 10 MB together")
        if not files:
            raise HTTPException(422, "no file was sent")
        try:
            out = tradebook.report(files, data.actions(), renames.renames(data.raw))
            return {**out, "closes": tradebook.latest_closes(data.processed / "bars500.parquet", {lot["symbol"] for lot in out["open_lots"]})}
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    def save_limits(rules: list = Body(..., embed=True), x_requested_with: str | None = Header(None), origin: str | None = Header(None), host: str = Header("")):
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "limits can only be changed from the app itself")
        try:
            saved = thresholds.save(rules, data.processed)
            return {"rules": saved, "now": thresholds.current(saved, data.processed)}
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    def save_result_notice(on: bool = Body(...), watch: list[str] = Body([]), holdings: list[str] = Body([]),
                           x_requested_with: str | None = Header(None), origin: str | None = Header(None), host: str = Header("")):
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "notices can only be changed from the app itself")
        try:
            return result_notice.save(data.processed, watch, holdings) if on else result_notice.off(data.processed)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    def journal_days() -> list[str]:
        index = data._parquet("NSE_NIFTY50_INDEX.parquet")
        return [] if index is None else sorted(str(t.date()) for t in pd.to_datetime(index.event_time, utc=True).dt.tz_convert("Asia/Kolkata"))

    def journal_read():
        try:
            rows = journal_grade.status(AuditLog(data.processed / decision_journal.PATH.name), journal_days())
        except ValueError as exc:      # a changed or damaged journal is said, never shown as if whole
            return {"entries": [], "score": None, "problem": str(exc)}
        return {"entries": rows[::-1], "score": journal_grade.score(rows), "problem": None}

    def journal_write(x_requested_with: str | None, origin: str | None, host: str, write):
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "the journal can only be written from the app itself")
        try:
            with journal_lock:
                write(AuditLog(data.processed / decision_journal.PATH.name))
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return journal_read()

    def journal_add(decision: str = Body(...), expectation: str = Body(...), sessions: int = Body(...), chance: int | None = Body(None),
                    x_requested_with: str | None = Header(None), origin: str | None = Header(None), host: str = Header("")):
        def write(log):
            decision_journal.entries(log)      # nothing is added after a damaged past
            decision_journal.add(log, decision, expectation, sessions, chance)
        return journal_write(x_requested_with, origin, host, write)

    def journal_mark(number: int = Body(...), came_true: bool = Body(...), x_requested_with: str | None = Header(None),
                     origin: str | None = Header(None), host: str = Header("")):
        return journal_write(x_requested_with, origin, host, lambda log: journal_grade.mark(log, journal_days(), number, came_true))

    journal_lock = threading.Lock()
    app.get("/api/journal")(journal_read)
    app.post("/api/journal")(journal_add)
    app.post("/api/journal/mark")(journal_mark)
    app.post("/api/tradebook")(trade_book)
    def save_holidays(dates: list = Body(..., embed=True), x_requested_with: str | None = Header(None), origin: str | None = Header(None), host: str = Header("")):
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "holidays can only be changed from the app itself")
        try:
            return holiday_file.save(dates, data.processed / "holidays.txt")
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    app.get("/api/holidays")(lambda: holiday_file.load(data.processed / "holidays.txt"))
    app.post("/api/holidays")(save_holidays)
    app.get("/api/limits")(lambda: thresholds.load(data.processed))
    app.post("/api/limits")(save_limits)
    app.get("/api/result-notice")(lambda: result_notice.state(data.processed))
    app.post("/api/result-notice")(save_result_notice)
    app.get("/api/review")(data.review)
    app.get("/api/calendar")(data.calendar)
    app.get("/api/freshness")(lambda: data.staleness())
    app.get("/api/records/check")(lambda: data.records_check())
    app.post("/api/refresh")(refresh)
    app.get("/api/refresh")(lambda: refresher.state)
    app.get("/api/overview")(data.overview)
    app.get("/api/stock/{iid}")(data.stock)
    app.get("/api/filings")(data.filings)
    app.get("/api/filings/categories")(data.categories)
    app.post("/api/portfolio")(portfolio_risk)   # POST only: amounts in a URL would be written to the access log
    app.get("/api/record")(data.record)
    app.get("/api/preopen")(data.preopen)
    app.get("/api/sector/{name}")(data.sector)
    app.get("/api/backup")(data.backup)
    app.get("/api/model")(data.model)
    app.get("/api/version")(lambda: about.version(WEB_DIR, data.processed))
    app.get("/api/disk")(lambda: about.disk_use(data.processed.parent))
    app.get("/api/datacheck")(lambda: about.data_check(data.raw, data.processed))
    app.get("/api/renames")(lambda: renames.renames(data.raw))
    app.get("/api/system")(data.system)
    m500 = market500 or Market500()
    app.get("/api/m500/day")(m500.day)
    app.get("/api/m500/brief")(m500.brief)
    app.get("/api/m500/history")(m500.history)
    app.get("/api/m500/sectors")(m500.sectors)
    app.get("/api/m500/week")(m500.week)
    app.get("/api/m500/symbols")(m500.symbols)
    app.get("/api/names")(lambda: names(m500.raw))
    def m500_stock(symbol: str):
        out = m500.stock(symbol)
        if out["forecast"] and (why := withheld(ctx, out["forecast_date"])):
            out |= {"forecast": None, "forecast_status": why}
        return out

    app.get("/api/m500/stock/{symbol}")(m500_stock)

    def usual_trading(holdings: dict[str, float] = Body(..., embed=True), x_requested_with: str | None = Header(None),
                      origin: str | None = Header(None), host: str = Header("")):
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "only the app itself may send holdings")
        if len(holdings) > 60 or not all(0 < v < 1e12 for v in holdings.values()):
            raise HTTPException(422, "up to 60 holdings with positive amounts")
        return m500.usual_trading({current_symbol(i): v for i, v in holdings.items()})

    app.post("/api/holdings/usual-trading")(usual_trading)

    def dividends_due(holdings: dict[str, float] = Body(..., embed=True), x_requested_with: str | None = Header(None),
                      origin: str | None = Header(None), host: str = Header("")):
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "only the app itself may send holdings")
        if len(holdings) > 60 or not all(0 < v < 1e12 for v in holdings.values()):
            raise HTTPException(422, "up to 60 holdings with positive amounts")
        closes = tradebook.latest_closes(data.processed / "bars500.parquet", {current_symbol(i) for i in holdings})
        covered = {current_symbol(i) for i in NIFTY50}
        return {"days": 45, **dividends.for_holdings(data.calendar(45)["events"], holdings, closes, current_symbol, covered)}

    app.post("/api/holdings/dividends")(dividends_due)
    app.get("/api/m500/screen")(m500.screen)
    app.get("/api/m500/screen.csv", response_class=PlainTextResponse)(lambda segment=None, sector=None, sort="surprise": _csv(m500.screen(segment, sector, sort, csv=True)))
    i500 = intraday or Intraday500()
    app.get("/api/i500/health")(i500.health)
    app.get("/api/i500/states")(i500.states)
    app.get("/api/i500/scan")(i500.scan)
    app.get("/api/i500/scan.csv", response_class=PlainTextResponse)(i500.scan_csv)
    app.get("/api/i500/scans")(i500.saved)
    app.get("/api/i500/scans/{name}")(i500.run_saved)
    app.get("/api/i500/breadth")(i500.breadth)
    app.get("/api/i500/play")(i500.play)
    app.get("/api/i500/stock/{symbol}")(i500.stock)
    app.get("/api/i500/replay/{day}")(i500.replay_ends)
    app.get("/api/i500/replay/{day}/{end}")(i500.replay_frame)
    attach_desk(app, desk_store or Store(data.processed, lambda: ctx.now_fn()))
    app.get("/", include_in_schema=False)(lambda: FileResponse(WEB_DIR / "index.html"))
    for page in PAGES:
        app.get(f"/{page}", include_in_schema=False)(lambda page=page: RedirectResponse(f"/#/{page}"))
    for page in PAGES_WITH_ARGUMENT:
        app.get(f"/{page}/{{arg}}", include_in_schema=False)(lambda arg, page=page: RedirectResponse(f"/#/{page}/{quote(arg)}"))
    app.get("/sw.js", include_in_schema=False)(lambda: FileResponse(WEB_DIR / "sw.js", media_type="text/javascript"))
    @app.middleware("http")
    async def revalidate(request, call_next):
        # Without this, browsers reuse old scripts after an update; ETags keep the re-check cheap.
        response = await call_next(request)
        if not request.url.path.startswith("/v3"):
            response.headers["Cache-Control"] = "no-cache"
        if request.url.path == "/" or request.url.path.startswith(("/static", "/sw.js", "/api")):
            # only this server's own scripts may run; the page cannot be framed or leak its address
            response.headers["Content-Security-Policy"] = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                                           "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Referrer-Policy"] = "no-referrer"
        return response

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
    return app
