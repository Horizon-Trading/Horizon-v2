"""The real app over a small in-memory stand-in for the database and Supabase Auth."""
import importlib
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch
from uuid import uuid4

import httpx
import src
from fastapi.testclient import TestClient
from postgrest.exceptions import APIError

ANA, BEN = "00000000-0000-4000-8000-00000000000a", "00000000-0000-4000-8000-00000000000b"
PASSWORDS = {"ana@example.com": (ANA, "ana-password"), "ben@example.com": (BEN, "ben-password")}
ACCOUNT_TABLES = {"user_sessions", "watchlists", "watchlist_tickers", "alert_preferences", "usage_consent", "feedback"}
SHARED = ("viewer", "shared-password-1")


class Table:
    """The few query steps the account code uses, over a list of rows."""
    def __init__(self, tables, name):
        self.tables, self.name, self.rows = tables, name, tables.setdefault(name, [])
        self.tests, self.action = [], lambda found: found

    def select(self, *_args): return self
    def limit(self, *_args): return self
    def order(self, *_args, **_kwargs): return self

    def eq(self, name, value):
        self.tests.append(lambda row: row[name] == value)
        return self

    def gt(self, name, value):
        self.tests.append(lambda row: row[name] > value)
        return self

    def lt(self, name, value):
        self.tests.append(lambda row: row[name] < value)
        return self

    def insert(self, row):
        created = {"id": str(uuid4()), "created_at": "2026-12-01T00:00:00+00:00", **row}
        if self.name == "watchlist_tickers" and not any(
                (parent["id"], parent["owner_id"]) == (row["watchlist_id"], row["owner_id"]) for parent in self.tables.get("watchlists", [])):
            raise APIError({"code": "23503", "message": "foreign key", "details": None, "hint": None})  # as the database does
        self.rows.append(created)
        self.tests.append(lambda candidate: candidate is created)
        return self

    def upsert(self, row, on_conflict, ignore_duplicates=False):
        same = [old for old in self.rows if all(old[key] == row[key] for key in on_conflict.split(","))]
        if not same:
            return self.insert(row)
        if not ignore_duplicates:
            same[0].update(row)
        return self

    def update(self, changes):
        def change(found):
            for row in found:
                row.update(changes)
            return found
        self.action = change
        return self

    def delete(self):
        def remove(found):
            self.rows[:] = [row for row in self.rows if not any(row is gone for gone in found)]
            return found
        self.action = remove
        return self

    def execute(self):
        found = [row for row in self.rows if all(test(row) for test in self.tests)]
        found = [dict(row) for row in self.action(found)]
        if self.name == "watchlists":
            for row in found:
                row["tickers"] = [{"ticker": item["ticker"]} for item in self.tables.get("watchlist_tickers", []) if item["watchlist_id"] == row["id"]]
        return SimpleNamespace(data=found)


def auth_server(request: httpx.Request) -> httpx.Response:
    import json
    if request.url.path.endswith("/logout"):
        return httpx.Response(204)
    body = json.loads(request.content)
    found = PASSWORDS.get(body["email"])
    if found is None or found[1] != body["password"]:
        return httpx.Response(400, json={"error_code": "invalid_credentials"})
    return httpx.Response(200, json={"access_token": "t", "user": {"id": found[0], "email": body["email"]}})


STATEFUL = ("main", "accounts", "watchlists", "alerts", "usage")


def unload() -> dict:
    """Forget every module that holds the database client or settings."""
    for name in STATEFUL:
        vars(src).pop(name, None)  # other tests can leave the attribute behind
    return {name: sys.modules.pop(name) for name in list(sys.modules)
            if name.startswith("src.routes") or name in {"src." + item for item in STATEFUL}}


def start(test, **overrides):
    """Returns (client, main module, database mock, stored account rows by table)."""
    config, db = ModuleType("src.config"), ModuleType("src.db")
    config.settings = SimpleNamespace(**{**dict(
        cors_origins=[], horizon_api_token="", api_cache_seconds=0, app_env="production", dashboard_user=SHARED[0],
        dashboard_password=SHARED[1], support_email="", supabase_url="http://auth.test", supabase_secret_key="secret",
        database_timeout_seconds=5, heartbeat_interval_seconds=300), **overrides})
    tables = {"user_sessions": []}
    db.supabase = MagicMock()
    fallback = MagicMock()
    db.supabase.table.side_effect = lambda name: Table(tables, name) if name in ACCOUNT_TABLES else fallback
    saved = unload()
    modules = patch.dict(sys.modules, {"src.config": config, "src.db": db})
    modules.start()
    main = importlib.import_module("src.main")
    accounts = importlib.import_module("src.accounts")
    real = httpx.Client
    transport = patch.object(accounts.httpx, "Client", lambda **kwargs: real(transport=httpx.MockTransport(auth_server), **kwargs))
    transport.start()

    def restore():
        transport.stop()
        unload()
        modules.stop()
        sys.modules.update(saved)
        main.cached.__globals__["clear"]()
    test.addCleanup(restore)
    main.cached.__globals__["clear"]()
    return TestClient(main.app), main, db.supabase, tables


def sign_in(client, name="ana@example.com", password="ana-password") -> dict:
    """Headers for a signed-in request."""
    response = client.post("/session", json={"name": name, "password": password})
    assert response.status_code == 200, response.text
    return {"x-horizon-session": response.json()["token"]}
