"""Data that belongs to one account. Every route takes its owner from the session."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, StringConstraints

from .. import watchlists
from ..accounts import account
from ..exposure import expose

router = APIRouter(prefix="/account", tags=["account"])
Owner = Annotated[str, Depends(account)]
Ticker = Annotated[str, Path(pattern=r"^\s*[A-Za-z][A-Za-z0-9.-]{0,14}\s*$")]


class WatchlistName(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60, pattern=r"^[^\x00-\x1f\x7f]+$")]


@router.get("/watchlists")
def get_watchlists(owner: Owner):
    return expose("watchlist", watchlists.lists(owner))


@router.post("/watchlists", status_code=201)
def create_watchlist(owner: Owner, body: WatchlistName):
    return expose("watchlist", watchlists.create(owner, body.name))


@router.put("/watchlists/{watchlist_id}", status_code=204)
def rename_watchlist(owner: Owner, watchlist_id: UUID, body: WatchlistName):
    watchlists.rename(owner, str(watchlist_id), body.name)


@router.delete("/watchlists/{watchlist_id}", status_code=204)
def delete_watchlist(owner: Owner, watchlist_id: UUID):
    watchlists.remove(owner, str(watchlist_id))


@router.put("/watchlists/{watchlist_id}/tickers/{ticker}", status_code=204)
def add_ticker(owner: Owner, watchlist_id: UUID, ticker: Ticker):
    watchlists.add_ticker(owner, str(watchlist_id), ticker.strip().upper())


@router.delete("/watchlists/{watchlist_id}/tickers/{ticker}", status_code=204)
def remove_ticker(owner: Owner, watchlist_id: UUID, ticker: Ticker):
    watchlists.remove_ticker(owner, str(watchlist_id), ticker.strip().upper())
