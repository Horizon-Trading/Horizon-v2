"""Stop alert messages from the link in one, without signing in."""
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from .. import alerts

router = APIRouter(tags=["account"])


class Unsubscribe(BaseModel):
    token: UUID


@router.post("/unsubscribe", status_code=204)
def unsubscribe(body: Unsubscribe):
    """Answers the same for an unknown token, so tokens cannot be tested."""
    alerts.unsubscribe(str(body.token))
