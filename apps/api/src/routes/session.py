from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field, SecretStr

from ..accounts import Viewer, sign_in, sign_out, viewer
from ..exposure import expose

router = APIRouter(prefix="/session", tags=["session"])


class Credentials(BaseModel):
    name: str = Field(min_length=1, max_length=254)
    password: SecretStr = Field(min_length=1, max_length=200)


def describe(who: Viewer | None) -> dict:
    return {"signed_in": who is not None, "email": who.email if who else None, "has_account": bool(who and who.user_id)}


@router.get("")
def get_session(request: Request):
    """Never an error for a signed-out visitor: the header asks on every page."""
    try:
        return expose("session", describe(viewer(request)))
    except HTTPException:
        return expose("session", describe(None))


@router.post("")
def create_session(credentials: Credentials):
    """The token is for the web server, which keeps it in an HttpOnly cookie."""
    token, expires_at, who = sign_in(credentials.name.strip(), credentials.password.get_secret_value())
    return {"token": token, "expires_at": expires_at, "session": expose("session", describe(who))}


@router.delete("", status_code=204)
def delete_session(request: Request):
    token = request.headers.get("x-horizon-session")
    if token:
        sign_out(token)
