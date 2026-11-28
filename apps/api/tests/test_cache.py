import unittest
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
