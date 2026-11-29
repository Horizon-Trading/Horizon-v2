import unittest
from unittest.mock import Mock, patch
import httpx
from postgrest.exceptions import APIError
from core.retry import backoff_delay, is_transient_failure, retry_persistence


class RetryTests(unittest.TestCase):
    def test_transient_write_retries_with_bound(self):
        operation = Mock(side_effect=[httpx.ConnectError("offline"), {"id": "saved"}])
        with patch("core.retry.time.sleep") as sleep:
            self.assertEqual(retry_persistence(operation), {"id": "saved"})
            sleep.assert_called_once()
            self.assertTrue(0.5 <= sleep.call_args.args[0] <= 1)
        operation = Mock(side_effect=httpx.ConnectError("offline"))
        with patch("core.retry.time.sleep"), self.assertRaises(httpx.ConnectError):
            retry_persistence(operation)
        self.assertEqual(operation.call_count, 3)

    def test_bad_input_is_not_retried(self):
        for error in (ValueError("bad input"), APIError({"code": "23505", "message": "duplicate"})):
            operation = Mock(side_effect=error)
            with self.subTest(error=error), patch("core.retry.time.sleep"), self.assertRaises(type(error)):
                retry_persistence(operation)
            self.assertEqual(operation.call_count, 1)

    def test_transient_classification(self):
        response = httpx.Response(503, request=httpx.Request("GET", "https://example.invalid"))
        for error in (httpx.ReadTimeout("slow"), TimeoutError(), APIError({"code": "57014"}),
                      APIError({"code": "53300"}), APIError({"code": "PGRST002"}),
                      httpx.HTTPStatusError("busy", request=response.request, response=response)):
            with self.subTest(error=error):
                self.assertTrue(is_transient_failure(error))
        for error in (ValueError(), KeyError("x"), APIError({"code": "23505"}), APIError({"code": "42501"})):
            with self.subTest(error=error):
                self.assertFalse(is_transient_failure(error))

    def test_backoff_is_bounded_exponential_with_jitter(self):
        self.assertEqual(backoff_delay(0, 30, 600), 30)
        self.assertEqual(backoff_delay(1, 30, 600, rng=lambda: 1), 60)
        self.assertEqual(backoff_delay(1, 30, 600, rng=lambda: 0), 30)
        self.assertEqual(backoff_delay(3, 30, 600, rng=lambda: 1), 240)
        self.assertEqual(backoff_delay(50, 30, 600, rng=lambda: 1), 600)
        self.assertLessEqual(max(backoff_delay(9, 30, 600) for _ in range(100)), 600)


if __name__ == "__main__":
    unittest.main()


class RetryStormTests(unittest.TestCase):
    def test_degraded_database_gets_a_single_attempt(self):
        from core import db_metrics
        operation = Mock(side_effect=httpx.ConnectError("offline"))
        with patch.object(db_metrics, "degraded", return_value=True), patch("core.retry.time.sleep") as sleep:
            with self.assertRaises(httpx.ConnectError):
                retry_persistence(operation)
        self.assertEqual(operation.call_count, 1)
        sleep.assert_not_called()

    def test_burst_during_outage_is_bounded(self):
        # 20 articles during an outage: without the breaker each would make
        # three attempts; once degraded, each makes one.
        from core import db_metrics
        db_metrics._failures.clear()
        db_metrics._degraded = False
        self.addCleanup(db_metrics._failures.clear)
        attempts = []

        def write():
            attempts.append(1)
            db_metrics.record("news_articles:POST", 0.01, True, overloaded=True)
            raise httpx.ConnectError("offline")

        with patch("core.retry.time.sleep"), self.assertLogs("core.db_metrics", "WARNING"):
            for _ in range(20):
                with self.assertRaises(httpx.ConnectError):
                    retry_persistence(write)
        self.assertEqual(len(attempts), 3 + 19)
        db_metrics._degraded = False
