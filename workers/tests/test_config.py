import os
import unittest
from unittest.mock import patch

from pydantic import ValidationError

from config import Settings

CREDENTIALS = {
    "supabase_url": "https://example.supabase.co",
    "supabase_secret_key": "test-secret",
    "alpaca_api_key_id": "test-key",
    "alpaca_api_secret_key": "test-secret",
}


class ConfigTests(unittest.TestCase):
    def test_deployment_needs_credentials_but_not_provider_url_overrides(self):
        with patch.dict(os.environ, {}, clear=True):
            settings = Settings(
                _env_file=None,
                supabase_url="https://example.supabase.co",
                supabase_secret_key="test-secret",
                alpaca_api_key_id="test-key",
                alpaca_api_secret_key="test-secret",
            )
        self.assertEqual(settings.alpaca_news_url, "wss://stream.data.alpaca.markets/v1beta1/news")
        self.assertEqual(settings.alpaca_data_url, "https://data.alpaca.markets/v2")
        self.assertEqual(settings.alpaca_paper_url, "https://paper-api.alpaca.markets/v2")
        self.assertFalse(settings.paper_trading_enabled)
        self.assertEqual(settings.recovery_interval_seconds, 300)
        self.assertEqual(settings.trading_interval_seconds, 30)
        self.assertEqual(settings.recovery_batch_size, 20)
        self.assertEqual(settings.database_timeout_seconds, 15)

    def test_schedule_intervals_are_configurable_and_bounded(self):
        with patch.dict(os.environ, {"RECOVERY_INTERVAL_SECONDS": "120", "TRADING_INTERVAL_SECONDS": "45"}, clear=True):
            settings = Settings(_env_file=None, **CREDENTIALS)
        self.assertEqual(settings.recovery_interval_seconds, 120)
        self.assertEqual(settings.trading_interval_seconds, 45)
        for name, value in (("recovery_interval_seconds", 0), ("recovery_interval_seconds", 7200),
                            ("trading_interval_seconds", 1), ("trading_interval_seconds", 600),
                            ("recovery_batch_size", 0), ("recovery_batch_size", 1000)):
            with self.subTest(name=name, value=value), patch.dict(os.environ, {}, clear=True):
                with self.assertRaises(ValidationError):
                    Settings(_env_file=None, **{**CREDENTIALS, name: value})


class EnvironmentExampleTests(unittest.TestCase):
    def test_every_worker_setting_is_documented_in_env_example(self):
        from pathlib import Path
        example = (Path(__file__).resolve().parents[2] / ".env.example").read_text()
        # APP_HOST/APP_PORT belong to the API and are documented there.
        missing = [name for name in Settings.model_fields
                   if name.upper() not in example and name not in ("app_host", "app_port")]
        self.assertEqual(missing, [])
