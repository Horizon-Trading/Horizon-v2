import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


class SecurityTests(unittest.TestCase):
    def test_token_required_except_liveness(self):
        config = ModuleType("src.config")
        config.settings = SimpleNamespace(
            cors_origins=[], horizon_api_token="test-token", app_env="development", dashboard_password=""
        )
        db = ModuleType("src.db")
        db.supabase = MagicMock()
        with patch.dict(sys.modules, {"src.config": config, "src.db": db}):
            from src import main
        with (
            patch.object(main, "settings", config.settings),
            patch.object(main, "supabase", db.supabase),
        ):
            client = TestClient(main.app)
            self.assertEqual(client.get("/health").status_code, 200)
            self.assertEqual(client.get("/ready").status_code, 401)
            self.assertEqual(
                client.get("/ready", headers={"x-horizon-token": "wrong"}).status_code,
                401,
            )
            ready = client.get("/ready", headers={"x-horizon-token": "test-token"})
            self.assertEqual(ready.status_code, 200)
            self.assertEqual(ready.json(), {"status": "ready", "database": "ok"})
            db.supabase.table.return_value.select.return_value.limit.return_value.execute.side_effect = main.APIError(
                {"code": "42501", "message": "sensitive provider detail", "details": None, "hint": None}
            )
            with self.assertLogs("src.main", level="WARNING") as logs:
                result = client.get("/ready", headers={"x-horizon-token": "test-token"})
            self.assertEqual(result.status_code, 503)
            self.assertEqual(result.json(), {"detail": "Data service unavailable"})
            self.assertIn("code=42501", logs.output[0])
            self.assertNotIn("sensitive provider detail", " ".join(logs.output))

    def test_liveness_does_not_touch_the_database(self):
        config = ModuleType("src.config")
        config.settings = SimpleNamespace(cors_origins=[], horizon_api_token="", app_env="development", dashboard_password="", api_cache_seconds=0)
        db = ModuleType("src.db")
        db.supabase = MagicMock()
        with patch.dict(sys.modules, {"src.config": config, "src.db": db}):
            from src import main
        with patch.object(main, "settings", config.settings), patch.object(main, "supabase", db.supabase):
            client = TestClient(main.app)
            db.supabase.table.return_value.select.return_value.limit.return_value.execute.side_effect = main.httpx.ConnectTimeout("down")
            self.assertEqual(client.get("/health").status_code, 200)
            db.supabase.table.assert_not_called()
            with self.assertLogs("src.main", level="WARNING"):
                self.assertEqual(client.get("/ready").status_code, 503)


class DatabaseTimeoutTests(unittest.TestCase):
    def test_api_database_requests_are_bounded(self):
        config = ModuleType("src.config")
        config.settings = SimpleNamespace(supabase_url="http://localhost", supabase_secret_key="t",
                                          database_timeout_seconds=10)
        with patch.dict(sys.modules, {"src.config": config}), patch("supabase.create_client") as create:
            sys.modules.pop("src.db", None)
            import src.db  # noqa: F401
            sys.modules.pop("src.db", None)
        self.assertEqual(create.call_args.kwargs["options"].postgrest_client_timeout, 10)
