from fastapi import APIRouter, HTTPException, Query, Response
from ..cache import cached
from ..db import supabase
from ..domain import NEWS_COLUMNS, decode_cursor, encode_cursor, keyset, news_with_latency
from ..exposure import expose

router = APIRouter(
    prefix="/news",
    tags=["news"],
)


@router.get("")
def get_news(response: Response, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0),
             cursor: str | None = Query(None, max_length=200)):
    """Newest news first. `cursor` (from X-Next-Cursor) avoids deep offsets."""
    query = supabase.table("news_events").select(NEWS_COLUMNS)
    try:
        query = keyset(query, "published_at", cursor)
    except ValueError:
        raise HTTPException(status_code=422, detail="Invalid cursor")
    query = query.order("published_at", desc=True).order("id")
    page = query.limit(limit) if cursor else query.range(offset, offset + limit - 1)
    rows = cached(("news", limit, offset, cursor), lambda: page.execute().data, response=response)
    if len(rows) == limit:
        response.headers["X-Next-Cursor"] = encode_cursor(rows[-1]["published_at"], rows[-1]["id"])
    return expose("news", [news_with_latency(row) for row in rows])


@router.get("/articles")
def get_articles(response: Response, limit: int = Query(50, ge=1, le=100), cursor: str | None = Query(None, max_length=200)):
    """Each article once, newest first, with every ticker it affects."""
    page = {"row_limit": limit, "after_time": None, "after_id": None}
    if cursor:
        try:
            page["after_time"], page["after_id"] = decode_cursor(cursor)
        except ValueError:
            raise HTTPException(status_code=422, detail="Invalid cursor")
    rows = cached(("articles", *page.values()), lambda: supabase.rpc("news_feed", page).execute().data, response=response)
    if len(rows) == limit:
        response.headers["X-Next-Cursor"] = encode_cursor(rows[-1]["published_at"], rows[-1]["id"])
    return expose("article", [news_with_latency(row) for row in rows])
