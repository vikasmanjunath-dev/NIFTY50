"""Read-only routes for the desk cards: GET /api/desk (the list) and GET /api/desk/{key}?name=value.
A card that takes holdings or a trade book is asked by POST with a JSON body, so rupee amounts never appear in an address or an access log."""
from __future__ import annotations

from fastapi import Body, FastAPI, Header, HTTPException, Request

from nifty_analyser import desk
from nifty_analyser.desk import trades
from nifty_analyser.desk.core import dated


def attach_desk(app: FastAPI, store: desk.Store) -> None:
    def show(key: str, request: Request):
        if key not in desk.CARDS:
            raise HTTPException(404, "no such card")
        args = {k: v[:200] for k, v in request.query_params.items() if k not in ("holdings", "book")}
        return desk.run(store, key, args)

    def post(key: str, args: dict = Body(...), x_requested_with: str | None = Header(None)):
        if x_requested_with != "nifty-web":          # cannot be sent from another site without a preflight, never granted
            raise HTTPException(403, "only the app itself may post here")
        if key not in desk.CARDS:
            raise HTTPException(404, "no such card")
        given = {str(k): str(v) for k, v in args.items()}
        if any(len(v) > 20_000 for k, v in given.items() if k != "book"):     # cutting would change an amount without saying
            raise HTTPException(413, "too long")
        return desk.run(store, key, given)

    app.get("/api/desk-book")(lambda: {"help": trades.HELP, "sample": trades.SAMPLE})
    app.get("/api/desk")(lambda: dated(store))
    app.get("/api/desk/{key}")(show)
    app.post("/api/desk/{key}")(post)
