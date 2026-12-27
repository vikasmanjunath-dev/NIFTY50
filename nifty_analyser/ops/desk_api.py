"""Read-only routes for the desk cards: GET /api/desk (the list) and GET /api/desk/{key}?name=value."""
from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request

from nifty_analyser import desk


def attach_desk(app: FastAPI, store: desk.Store) -> None:
    def show(key: str, request: Request):
        if key not in desk.CARDS:
            raise HTTPException(404, "no such card")
        args = {k: v[:200] for k, v in request.query_params.items()}
        return desk.run(store, key, args)

    app.get("/api/desk")(desk.listing)
    app.get("/api/desk/{key}")(show)
