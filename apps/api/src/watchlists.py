"""Watchlists of one account. Every query is limited to `owner`, which routes take
from the session and never from the request."""
from fastapi import HTTPException
from postgrest.exceptions import APIError

from .db import supabase
from .domain import WATCHLIST_COLUMNS

NOT_FOUND = HTTPException(status_code=404, detail="Watchlist not found")


def lists(owner: str) -> list[dict]:
    rows = (supabase.table("watchlists").select(WATCHLIST_COLUMNS).eq("owner_id", owner)
            .order("created_at").order("id").limit(20).execute().data)
    return [{**row, "tickers": sorted(item["ticker"] for item in row["tickers"])} for row in rows]


def tickers(owner: str, watchlist_id: str) -> list[str]:
    rows = (supabase.table("watchlists").select(WATCHLIST_COLUMNS).eq("owner_id", owner)
            .eq("id", watchlist_id).limit(1).execute().data)
    if not rows:
        raise NOT_FOUND
    return sorted(item["ticker"] for item in rows[0]["tickers"])


def create(owner: str, name: str) -> dict:
    with refusals():
        row = supabase.table("watchlists").insert({"owner_id": owner, "name": name}).execute().data[0]
    return {**row, "tickers": []}


def rename(owner: str, watchlist_id: str, name: str) -> None:
    with refusals():
        rows = (supabase.table("watchlists").update({"name": name}).eq("owner_id", owner).eq("id", watchlist_id).execute().data)
    if not rows:
        raise NOT_FOUND


def remove(owner: str, watchlist_id: str) -> None:
    if not supabase.table("watchlists").delete().eq("owner_id", owner).eq("id", watchlist_id).execute().data:
        raise NOT_FOUND


def add_ticker(owner: str, watchlist_id: str, ticker: str) -> None:
    """Adding a symbol again changes nothing."""
    row = {"watchlist_id": watchlist_id, "owner_id": owner, "ticker": ticker}
    with refusals():
        supabase.table("watchlist_tickers").upsert(row, on_conflict="watchlist_id,ticker", ignore_duplicates=True).execute()


def remove_ticker(owner: str, watchlist_id: str, ticker: str) -> None:
    (supabase.table("watchlist_tickers").delete().eq("owner_id", owner).eq("watchlist_id", watchlist_id)
     .eq("ticker", ticker).execute())


class refusals:
    """Turns the database's own rules into answers for the user."""
    def __enter__(self):
        return self

    def __exit__(self, _kind, error, _trace):
        if isinstance(error, APIError):
            if error.code == "23505":
                raise HTTPException(status_code=409, detail="You already have a watchlist with this name")
            if error.code == "23503":  # not a list of this owner
                raise NOT_FOUND
            if error.code == "P0001":
                raise HTTPException(status_code=409, detail=error.message + ". Remove one first.")
