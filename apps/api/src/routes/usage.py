"""Opt-in usage events. The page asks first; without an account they are anonymous."""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel

from .. import usage
from ..exposure import expose
from ..limits import limit_visitor
from .account import Owner

router = APIRouter(tags=["usage"])


class Consent(BaseModel):
    allowed: bool


class SampleOpened(BaseModel):
    event_id: UUID


class AccountEvent(BaseModel):
    event_id: UUID
    kind: Literal["visit", "signal_inspected"]


@router.get("/account/usage")
def get_consent(owner: Owner):
    return expose("usage_consent", {"allowed": usage.consent(owner)})


@router.put("/account/usage", status_code=204)
def set_consent(owner: Owner, body: Consent):
    usage.set_consent(owner, body.allowed)


@router.post("/account/usage/events", status_code=204)
def account_event(owner: Owner, body: AccountEvent):
    usage.record(body.kind, owner, str(body.event_id))


@router.post("/usage/sample", status_code=204)
def sample_opened(request: Request, body: SampleOpened):
    limit_visitor(request, "sample", 30)
    usage.record("sample_opened", event_id=str(body.event_id))
