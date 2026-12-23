"""Data that belongs to one account. Every route takes its owner from the session."""
from datetime import time
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Path
from pydantic import BaseModel, Field, StringConstraints, model_validator

from .. import alerts, usage, watchlists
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
    created = watchlists.create(owner, body.name)
    usage.record("watchlist_created", owner)
    return expose("watchlist", created)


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


class AlertPreferences(BaseModel):
    enabled: bool = False
    paused: bool = False
    watchlist_id: UUID | None = None
    min_score: float = Field(60, ge=0, le=100, allow_inf_nan=False)
    direction: Literal["long", "watch"] | None = None
    quiet_start: time | None = None
    quiet_end: time | None = None
    time_zone: str = Field("America/New_York", max_length=60, pattern=r"^[A-Za-z0-9_+/-]+$")

    @model_validator(mode="after")
    def consistent(self):
        if (self.quiet_start is None) != (self.quiet_end is None):
            raise ValueError("Quiet hours need a start and an end")
        if self.quiet_start is not None and self.quiet_start == self.quiet_end:
            raise ValueError("Quiet hours must start and end at different times")
        if any(value is not None and value.tzinfo for value in (self.quiet_start, self.quiet_end)):
            raise ValueError("Quiet hours are local times")
        if self.enabled and self.watchlist_id is None:
            raise ValueError("Choose a watchlist to turn alerts on")
        return self


@router.get("/alerts")
def get_alert_preferences(owner: Owner):
    """Defaults until the first save; then the page suggests the device's time zone."""
    return expose("alert_preferences", alerts.preferences(owner) or {**AlertPreferences().model_dump(mode="json"), "time_zone": None})


@router.put("/alerts")
def save_alert_preferences(owner: Owner, body: AlertPreferences):
    return expose("alert_preferences", alerts.save(owner, body.model_dump(mode="json")))
