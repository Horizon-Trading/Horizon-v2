"""Opt-in usage events. The database drops events of accounts that did not agree."""
import logging
from uuid import uuid4

import httpx
from postgrest.exceptions import APIError

from .db import supabase


def consent(owner: str) -> bool | None:
    """None until the person has chosen."""
    rows = supabase.table("usage_consent").select("allowed").eq("owner_id", owner).limit(1).execute().data
    return rows[0]["allowed"] if rows else None


def set_consent(owner: str, allowed: bool) -> None:
    supabase.rpc("set_usage_consent", {"owner": owner, "allowed": allowed}).execute()


def record(kind: str, owner: str | None = None, event_id: str | None = None) -> None:
    """Measuring must never break what the person was doing."""
    try:
        supabase.rpc("record_usage", {"event_id": event_id or str(uuid4()), "kind": kind, "owner": owner}).execute()
    except (APIError, httpx.HTTPError) as error:
        logging.getLogger(__name__).warning("Usage event not recorded kind=%s error=%s", kind, type(error).__name__)
