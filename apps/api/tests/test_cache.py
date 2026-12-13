import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from src import cache


class CacheTests(unittest.TestCase):
    def setUp(self):
        cache.clear()

    def test_reuses_value_within_ttl_then_refreshes(self):
        calls = []
        compute = lambda: calls.append(1) or len(calls)
        with patch.object(cache, "monotonic", side_effect=[0, 5, 11]):
            self.assertEqual(cache.cached("k", compute, ttl=10), 1)
            self.assertEqual(cache.cached("k", compute, ttl=10), 1)
            self.assertEqual(cache.cached("k", compute, ttl=10), 2)

    def test_keys_are_independent_and_zero_ttl_disables(self):
        self.assertEqual(cache.cached(("news", 0), lambda: "a", ttl=10), "a")
        self.assertEqual(cache.cached(("news", 20), lambda: "b", ttl=10), "b")
        self.assertEqual(cache.cached("off", lambda: 1, ttl=0), 1)
        self.assertEqual(cache.cached("off", lambda: 2, ttl=0), 2)

    def test_failures_are_not_cached(self):
        def fail():
            raise RuntimeError("database unavailable")
        with self.assertRaises(RuntimeError):
            cache.cached("k", fail, ttl=10)
        self.assertEqual(cache.cached("k", lambda: "ok", ttl=10), "ok")

    def test_size_is_bounded(self):
        for index in range(cache.MAX_ENTRIES + 50):
            cache.cached(index, lambda: index, ttl=60)
        self.assertLessEqual(len(cache._entries), cache.MAX_ENTRIES)

    def test_concurrent_identical_requests_share_one_query(self):
        started, release, calls = threading.Event(), threading.Event(), []

        def slow():
            calls.append(1)
            started.set()
            release.wait(5)
            return "rows"

        with ThreadPoolExecutor(4) as pool:
            first = pool.submit(cache.cached, "feed", slow, 0)
            started.wait(5)
            followers = [pool.submit(cache.cached, "feed", slow, 0) for _ in range(3)]
            time.sleep(0.2)  # let followers reach the pending result
            release.set()
            results = [first.result(5)] + [f.result(5) for f in followers]
        self.assertEqual(results, ["rows"] * 4)
        self.assertEqual(len(calls), 1)
        self.assertEqual(cache._pending, {})

    def test_followers_receive_the_leaders_error(self):
        started, release = threading.Event(), threading.Event()

        def failing():
            started.set()
            release.wait(5)
            raise RuntimeError("timeout")

        with ThreadPoolExecutor(2) as pool:
            first = pool.submit(cache.cached, "feed", failing, 10)
            started.wait(5)
            follower = pool.submit(cache.cached, "feed", failing, 10)
            time.sleep(0.2)
            release.set()
            for future in (first, follower):
                with self.assertRaises(RuntimeError):
                    future.result(5)
        self.assertEqual(cache.cached("feed", lambda: "recovered", 10), "recovered")

    def test_database_failure_serves_recent_value_marked_stale(self):
        from fastapi import Response
        from postgrest.exceptions import APIError
        def down():
            raise APIError({"code": "57014", "message": "timeout", "details": None, "hint": None})
        with patch.object(cache, "monotonic", side_effect=[0, 30, 30 + cache.STALE_SECONDS + 20]):
            cache.cached("feed", lambda: ["rows"], ttl=10)
            response = Response()
            self.assertEqual(cache.cached("feed", down, ttl=10, response=response), ["rows"])
            self.assertEqual(response.headers["X-Data-Stale"], "true")
            self.assertEqual(response.headers["X-Data-Age-Seconds"], "20")
            with self.assertRaises(APIError):
                cache.cached("feed", down, ttl=10)

    def test_programming_errors_are_never_hidden_by_stale_data(self):
        cache.cached("feed", lambda: ["rows"], ttl=0.001)
        time.sleep(0.01)
        with self.assertRaises(KeyError):
            cache.cached("feed", lambda: {}["missing"], ttl=10)


class EnvironmentExampleTests(unittest.TestCase):
    def test_every_api_setting_is_documented(self):
        from pathlib import Path
        from src.config import Settings
        root = Path(__file__).resolve().parents[1]
        examples = (root / ".env.example").read_text() + (root.parents[1] / ".env.example").read_text()
        self.assertEqual([name for name in Settings.model_fields if name.upper() not in examples], [])
