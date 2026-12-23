"""Requests to join the beta. Closed until SUPPORT_EMAIL names someone who can delete them."""
import logging
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Request
from postgrest.exceptions import APIError
from pydantic import BaseModel, StringConstraints

from ..config import settings
from ..db import supabase
from ..exposure import PUBLIC, expose
from ..limits import limit_visitor

router = APIRouter(prefix="/beta", tags=["beta"])


class BetaRequest(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")]
    contact_preference: Literal["invite_only", "updates"]
    workflow: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""
    website: str = ""  # hidden on the page; only programs fill it in


@router.get("")
def beta_state():
    return expose("beta", {"open": bool(settings.support_email), "contact": settings.support_email or None}, PUBLIC)


@router.post("", status_code=202)
def request_beta(request: Request, body: BetaRequest):
    """The answer never tells whether the address was already on the list."""
    if not settings.support_email:
        raise HTTPException(status_code=404, detail="The beta is not taking requests")
    limit_visitor(request, "beta", 5)
    if not body.website:
        try:
            supabase.rpc("request_beta", {"email": body.email, "contact_preference": body.contact_preference, "workflow": body.workflow or None}).execute()
        except APIError as error:
            if error.code != "P0001":
                raise
            logging.getLogger(__name__).warning("Beta requests reached the hourly limit")
            raise HTTPException(status_code=429, detail="Too many requests. Try again later.")
    return {"status": "received"}
