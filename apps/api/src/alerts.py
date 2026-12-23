"""Alert preferences of one account. `owner` comes from the session."""
from fastapi import HTTPException
from postgrest.exceptions import APIError

from .db import supabase
from .domain import ALERT_PREFERENCE_COLUMNS


def preferences(owner: str) -> dict | None:
    rows = supabase.table("alert_preferences").select(ALERT_PREFERENCE_COLUMNS).eq("owner_id", owner).limit(1).execute().data
    return rows[0] if rows else None


def unsubscribe(token: str) -> None:
    """The database also cancels alerts that are still waiting."""
    supabase.table("alert_preferences").update({"enabled": False}).eq("unsubscribe_token", token).eq("enabled", True).execute()


def save(owner: str, values: dict) -> dict:
    try:
        return supabase.table("alert_preferences").upsert({**values, "owner_id": owner}, on_conflict="owner_id").execute().data[0]
    except APIError as error:
        if error.code == "23503":  # not a watchlist of this owner
            raise HTTPException(status_code=422, detail="Choose one of your watchlists")
        if error.code == "22023":
            raise HTTPException(status_code=422, detail="Unknown time zone")
        raise
