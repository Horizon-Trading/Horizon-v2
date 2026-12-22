"""The real app over a small in-memory stand-in for the database and Supabase Auth."""
import importlib
import sys
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

import httpx
from fastapi.testclient import TestClient

ANA, BEN = "00000000-0000-4000-8000-00000000000a", "00000000-0000-4000-8000-00000000000b"
PASSWORDS = {"ana@example.com": (ANA, "ana-password"), "ben@example.com": (BEN, "ben-password")}
SHARED = ("viewer", "shared-password-1")


class Table:
    """The few query steps the account code uses, over a list of rows."""
    def __init__(self, rows):
        self.rows, self.tests, self.action = rows, [], lambda found: found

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
        self.rows.append(dict(row))
        self.tests.append(lambda _row: False)
        return self

    def delete(self):
        def remove(found):
            self.rows[:] = [row for row in self.rows if row not in found]
            return found
        self.action = remove
        return self

    def execute(self):
        found = [row for row in self.rows if all(test(row) for test in self.tests)]
        return SimpleNamespace(data=self.action(found))


def auth_server(request: httpx.Request) -> httpx.Response:
    import json
    if request.url.path.endswith("/logout"):
        return httpx.Response(204)
    body = json.loads(request.content)
    found = PASSWORDS.get(body["email"])
    if found is None or found[1] != body["password"]:
        return httpx.Response(400, json={"error_code": "invalid_credentials"})
    return httpx.Response(200, json={"access_token": "t", "user": {"id": found[0], "email": body["email"]}})


def start(test, **overrides):
    """Returns (client, main module, database mock, stored sessions)."""
    config, db = ModuleType("src.config"), ModuleType("src.db")
    config.settings = SimpleNamespace(**{**dict(
        cors_origins=[], horizon_api_token="", api_cache_seconds=0, app_env="production", dashboard_user=SHARED[0],
        dashboard_password=SHARED[1], supabase_url="http://auth.test", supabase_secret_key="secret",
        database_timeout_seconds=5, heartbeat_interval_seconds=300), **overrides})
    sessions = []
    db.supabase = MagicMock()
    fallback = MagicMock()
    db.supabase.table.side_effect = lambda name: Table(sessions) if name == "user_sessions" else fallback
    names = [name for name in sys.modules if name == "src.main" or name == "src.accounts" or name.startswith("src.routes")]
    saved = {name: sys.modules.pop(name) for name in names}
    modules = patch.dict(sys.modules, {"src.config": config, "src.db": db})
    modules.start()
    main = importlib.import_module("src.main")
    accounts = importlib.import_module("src.accounts")
    real = httpx.Client
    transport = patch.object(accounts.httpx, "Client", lambda **kwargs: real(transport=httpx.MockTransport(auth_server), **kwargs))
    transport.start()

    def restore():
        transport.stop()
        modules.stop()
        for name in [name for name in sys.modules if name in ("src.main", "src.accounts") or name.startswith("src.routes")]:
            sys.modules.pop(name)
        sys.modules.update(saved)
        main.cached.__globals__["clear"]()
    test.addCleanup(restore)
    main.cached.__globals__["clear"]()
    return TestClient(main.app), main, db.supabase, sessions


def sign_in(client, name="ana@example.com", password="ana-password") -> dict:
    """Headers for a signed-in request."""
    response = client.post("/session", json={"name": name, "password": password})
    assert response.status_code == 200, response.text
    return {"x-horizon-session": response.json()["token"]}
