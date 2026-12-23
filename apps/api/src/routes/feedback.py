"""Private feedback of one account."""
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException
from postgrest.exceptions import APIError
from pydantic import BaseModel, StringConstraints

from ..db import supabase
from ..domain import FEEDBACK_COLUMNS
from ..exposure import expose
from .account import Owner

router = APIRouter(prefix="/account/feedback", tags=["feedback"])


class Feedback(BaseModel):
    did_next: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)]
    would_miss: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""
    may_contact: bool = False


@router.get("")
def get_feedback(owner: Owner):
    rows = (supabase.table("feedback").select(FEEDBACK_COLUMNS).eq("owner_id", owner)
            .order("created_at", desc=True).limit(50).execute().data)
    return expose("feedback", rows)


@router.post("", status_code=201)
def send_feedback(owner: Owner, body: Feedback):
    row = {**body.model_dump(), "would_miss": body.would_miss or None, "owner_id": owner}
    try:
        return expose("feedback", supabase.table("feedback").insert(row).execute().data[0])
    except APIError as error:
        if error.code == "P0001":
            raise HTTPException(status_code=409, detail="You have sent 50 answers. Delete one first.")
        raise


@router.delete("/{feedback_id}", status_code=204)
def delete_feedback(owner: Owner, feedback_id: UUID):
    if not supabase.table("feedback").delete().eq("owner_id", owner).eq("id", str(feedback_id)).execute().data:
        raise HTTPException(status_code=404, detail="Feedback not found")
