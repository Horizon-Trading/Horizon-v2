from datetime import datetime, timezone

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from secrets import compare_digest
from .config import settings
from .accounts import viewer
from .cache import cached
from .db import supabase
from .domain import FEED_GAP_COLUMNS, WORKER_STATUS_COLUMNS
from .exposure import PUBLIC, expose
from .feed import feed_status
from postgrest.exceptions import APIError
import httpx
import logging
import re

from .routes.news import router as news_router
from .routes.signals import router as signals_router
from .routes.portfolio import router as portfolio_router
from .routes.performance import router as performance_router
from .routes.sample import router as sample_router
from .routes.account import router as account_router
from .routes.beta import router as beta_router
from .routes.feedback import router as feedback_router
from .routes.session import router as session_router
from .routes.unsubscribe import router as unsubscribe_router
from .routes.usage import router as usage_router

app = FastAPI(
    title="Horizon API",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# The routers below need a signed-in visitor (see test_accounts.py).
for private in (news_router, signals_router, portfolio_router, performance_router):
    app.include_router(private, dependencies=[Depends(viewer)])
app.include_router(account_router)
app.include_router(beta_router)
app.include_router(feedback_router)
app.include_router(session_router)
app.include_router(unsubscribe_router)
app.include_router(usage_router)
app.include_router(sample_router)


@app.middleware("http")
async def authenticate(request: Request, call_next):
    if request.url.path != "/health" and settings.horizon_api_token:
        if not compare_digest(
            request.headers.get("x-horizon-token", ""), settings.horizon_api_token
        ):
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
    return await call_next(request)


async def dependency_error(request: Request, exc: Exception):
    # Log diagnostic codes only, never provider messages, URLs or credentials.
    code = str(getattr(exc, "code", ""))
    code = code if re.fullmatch(r"[A-Za-z0-9_]{1,32}", code) else "unknown"
    response = getattr(exc, "response", None)
    logging.getLogger(__name__).warning(
        "Dependency failure error=%s code=%s http_status=%s",
        type(exc).__name__, code, getattr(response, "status_code", "unknown"),
    )
    return JSONResponse(status_code=503, content={"detail": "Data service unavailable"})


app.add_exception_handler(APIError, dependency_error)
app.add_exception_handler(httpx.HTTPError, dependency_error)


@app.get("/health")
def health():
    """Liveness: the process serves requests. No dependencies are checked, so
    a database incident does not make the platform restart healthy API
    processes."""
    return {"status": "ok"}


def check_database():
    supabase.table("signals").select("id").limit(1).execute()
    return {"status": "ready", "database": "ok"}


@app.get("/ready")
def ready():
    """Readiness: the API can reach the database (503 otherwise). Probes and
    dashboards share one check per cache window instead of one query each."""
    return cached(("ready",), check_database, ttl=getattr(settings, "api_cache_seconds", 0))


def load_status():
    """Worker heartbeats, recovery queue sizes and the latest news feed gaps."""
    workers = supabase.table("worker_status").select(WORKER_STATUS_COLUMNS).execute().data
    backlog = supabase.rpc("recovery_backlog").execute().data
    gaps = supabase.table("feed_gaps").select(FEED_GAP_COLUMNS).order("id", desc=True).limit(20).execute().data
    latest = (supabase.table("news_articles").select("received_at").eq("provider", "alpaca")
              .order("received_at", desc=True).limit(1).execute().data)
    # Evaluated with the data, so a cached copy keeps the time it was true.
    feed = feed_status(datetime.now(timezone.utc), workers, latest[0]["received_at"] if latest else None,
                       backlog.get("oldest_pending_snapshot"), sum(gap["status"] == "open" for gap in gaps),
                       settings.heartbeat_interval_seconds)
    return {"feed": feed, "workers": workers, "recovery_backlog": backlog, "feed_gaps": gaps}


def shared_status(response: Response):
    return cached(("status",), load_status, ttl=max(15, settings.api_cache_seconds), response=response)


@app.get("/status", dependencies=[Depends(viewer)])
def status(response: Response):
    value = shared_status(response)
    return {**value, "feed": expose("feed", value["feed"])}


@app.get("/feed-status")
def public_feed_status(response: Response):
    """The only live data shown without signing in."""
    return expose("feed", shared_status(response)["feed"], PUBLIC)
