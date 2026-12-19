"""Offline regression tests: never read credentials or contact real services."""

import asyncio
import importlib
import sys
import unittest
from types import ModuleType, SimpleNamespace
from unittest.mock import MagicMock, patch


class PipelineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = ModuleType("config")
        config.settings = SimpleNamespace(
            supabase_url="http://localhost:54321",
            supabase_secret_key="test", database_timeout_seconds=15,
            alpaca_data_url="https://data.alpaca.markets/v2",
            alpaca_news_url="wss://example.invalid",
            alpaca_api_key_id="test",
            alpaca_api_secret_key="test",
            log_level="INFO",
        )
        cls.modules = patch.dict(sys.modules, {"config": config})
        cls.modules.start()
        cls.client = patch("supabase.create_client", return_value=MagicMock())
        cls.client.start()
        cls.process = importlib.import_module("news.process")
        cls.market = importlib.import_module("market_data.market_data")
        cls.stream = importlib.import_module("news.stream")

    @classmethod
    def tearDownClass(cls):
        cls.client.stop()
        cls.modules.stop()

    def article(self, symbols=None):
        return {
            "id": 42,
            "headline": "Event",
            "url": "https://example.com/news",
            "created_at": "2026-11-04T15:00:00Z",
            "symbols": symbols if symbols is not None else ["NVDA", "AMD"],
        }

    def setUp(self):
        get = patch.object(self.process, "get_snapshot", return_value=None)
        attempt = patch.object(self.process, "record_snapshot_attempt")
        self.get_saved = get.start()
        self.attempt = attempt.start()
        self.addCleanup(get.stop)
        self.addCleanup(attempt.stop)
        article = patch.object(self.process, "save_article", return_value={"id": "article-1"})
        self.save_article = article.start()
        self.addCleanup(article.stop)
        # Default: batch write unavailable, exercising the per-ticker fallback.
        batch = patch.object(self.process, "save_events", side_effect=RuntimeError("batch"))
        self.save_events = batch.start()
        self.addCleanup(batch.stop)
        for name, value in (
            ("pending_signal_events", []),
            ("score_signal", {}),
            ("save_signal", {}),
        ):
            mock = patch.object(self.process, name, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)

    def test_repeated_delivery_reuses_original_snapshot(self):
        self.get_saved.return_value = {"id": "original", "price": 12}
        with patch.object(self.process, "get_market_snapshot") as get:
            self.assertEqual(
                self.process.capture_snapshot({"id": "news", "snapshot_attempts": 1})["id"], "original"
            )
            get.assert_not_called()
            self.attempt.assert_not_called()

    def test_exhausted_and_not_due_retries_do_not_call_provider(self):
        with patch.object(self.process, "get_market_snapshot") as get:
            self.process.capture_snapshot({"id": "a", "snapshot_attempts": 5})
            self.process.capture_snapshot(
                {"id": "b", "snapshot_attempts": 1, "next_snapshot_attempt_at": "2099-01-01T00:00:00Z"}
            )
            get.assert_not_called()

    def test_recovery_continues_after_one_failed_event(self):
        with (
            patch.object(
                self.process,
                "pending_snapshot_events",
                return_value=[{"id": "a"}, {"id": "b"}],
            ),
            patch.object(
                self.process, "capture_snapshot", side_effect=[RuntimeError(), {}]
            ) as capture,
        ):
            self.process.recover_snapshots()
            self.assertEqual(capture.call_count, 2)

    def test_failed_signal_retry_consumes_budget(self):
        with (
            patch.object(self.process, "pending_snapshot_events", return_value=[]),
            patch.object(self.process, "pending_signal_events", return_value=[{"id": "a"}, {"id": "b"}]),
            patch.object(self.process, "process_saved_event", side_effect=[ValueError(), None]),
            patch.object(self.process, "record_signal_failure") as failure,
        ):
            self.process.recover_snapshots()
        failure.assert_called_once_with({"id": "a"}, "ValueError")

    def test_recovery_batches_are_bounded_and_exclude_payloads(self):
        repository = importlib.import_module("news.repository")
        db = MagicMock()
        with patch.object(repository, "supabase", db):
            repository.pending_snapshot_events(7)
        db.rpc.assert_called_once_with("pending_snapshot_events", {"batch_size": 7})
        columns = db.rpc.return_value.select.call_args.args[0]
        self.assertNotIn("raw_data", columns)
        self.assertNotIn("*", columns)
        with (
            patch.object(self.process, "pending_snapshot_events", return_value=[]) as snapshots,
            patch.object(self.process, "pending_signal_events", return_value=[]) as signals,
        ):
            self.process.recover_snapshots(5)
        snapshots.assert_called_once_with(5)
        signals.assert_called_once_with(5)

    def test_replayed_complete_event_is_not_rescored(self):
        with (
            patch.object(self.process, "capture_snapshot") as capture,
            patch.object(self.process, "score_signal") as score,
        ):
            self.process.process_saved_event({"id": "e", "awaiting_snapshot": False, "awaiting_signal": False})
            capture.assert_not_called()
            score.assert_not_called()
            capture.return_value = {"id": "s"}
            self.process.process_saved_event({"id": "e", "awaiting_snapshot": False, "awaiting_signal": True})
            score.assert_called_once()

    def test_symbols_are_validated_and_deduplicated(self):
        article = self.article(["NVDA", None, "../bad", "AMD", "nvda", "BRK.B"])
        rows = self.process.normalize_article(article)
        self.assertEqual([r["ticker"] for r in rows], ["NVDA", "AMD", "BRK.B"])
        # The provider payload is stored once on news_articles, not per ticker.
        self.assertNotIn("raw_data", rows[0])
        self.assertIs(self.process.article_record(article)["raw_data"], article)

    def test_bad_article_does_not_persist(self):
        with patch.object(self.process, "save_event") as save:
            for article in (
                None,
                {},
                self.article("NVDA"),
                {**self.article(), "id": None},
            ):
                self.process.process_news(article)
            save.assert_not_called()

    def test_failed_ticker_does_not_block_next_and_saved_id_is_used(self):
        with (
            patch.object(
                self.process,
                "save_event",
                side_effect=[
                    RuntimeError("offline"),
                    {"id": "persisted", "ticker": "AMD"},
                ],
            ),
            patch.object(
                self.process, "get_market_snapshot", return_value={"price": 123}
            ) as get,
            patch.object(self.process, "save_snapshot") as save,
        ):
            self.process.process_news(self.article())
            get.assert_called_once_with("AMD")
            save.assert_called_once_with("persisted", {"price": 123})

    def test_snapshot_failure_does_not_block_next_ticker(self):
        with (
            patch.object(
                self.process,
                "save_event",
                side_effect=[
                    {"id": "a", "ticker": "NVDA"},
                    {"id": "b", "ticker": "AMD"},
                ],
            ),
            patch.object(
                self.process,
                "get_market_snapshot",
                side_effect=[ValueError(), {"price": 123}],
            ),
            patch.object(self.process, "save_snapshot") as save,
        ):
            self.process.process_news(self.article())
            save.assert_called_once_with("b", {"price": 123})

    def test_multi_symbol_article_is_saved_once_and_referenced(self):
        with (
            patch.object(self.process, "save_event", side_effect=lambda e: {**e, "id": "event-" + e["ticker"]}) as save,
            patch.object(self.process, "process_saved_event"),
        ):
            self.process.process_news(self.article(["NVDA", "AMD", "TSM"]))
        self.save_article.assert_called_once()
        record = self.save_article.call_args.args[0]
        self.assertEqual((record["provider"], record["provider_article_id"]), ("alpaca", "42"))
        self.assertEqual(record["symbols"], ["NVDA", "AMD", "TSM"])
        self.assertEqual([c.args[0]["article_id"] for c in save.call_args_list], ["article-1"] * 3)

    def test_article_and_events_share_one_receipt_time(self):
        self.save_events.side_effect = lambda events: [{**e, "id": "id-" + e["ticker"]} for e in events]
        with patch.object(self.process, "process_saved_event"):
            self.process.process_news(self.article())
        times = {self.save_article.call_args.args[0]["received_at"]}
        times.update(event["received_at"] for event in self.save_events.call_args.args[0])
        self.assertEqual(len(times), 1)
        self.assertTrue(times.pop().endswith("+00:00"))

    def test_events_carry_the_provider_revision_time(self):
        self.save_events.side_effect = lambda events: [{**e, "id": "id-" + e["ticker"]} for e in events]
        with patch.object(self.process, "process_saved_event"):
            self.process.process_news({**self.article(), "updated_at": "2026-11-04T15:05:00Z"})
        self.assertEqual({event["provider_updated_at"] for event in self.save_events.call_args.args[0]},
                         {"2026-11-04T15:05:00Z"})

    def test_replayed_processed_article_touches_no_provider_or_scoring(self):
        # A full stream replay: the article and both ticker events already
        # exist and are complete, so nothing downstream runs again.
        self.save_events.side_effect = lambda events: [
            {**e, "id": "id-" + e["ticker"], "awaiting_snapshot": False, "awaiting_signal": False} for e in events]
        with (
            patch.object(self.process, "get_market_snapshot") as provider,
            patch.object(self.process, "save_snapshot") as snapshot,
            patch.object(self.process, "save_signal") as signal,
        ):
            self.process.process_news(self.article(["NVDA", "AMD"]))
            self.process.process_news(self.article(["NVDA", "AMD"]))
        self.assertEqual(self.save_article.call_count, 2)
        provider.assert_not_called()
        snapshot.assert_not_called()
        signal.assert_not_called()
        self.get_saved.assert_not_called()

    def test_ticker_events_carry_no_provider_payload(self):
        self.save_events.side_effect = lambda events: [{**e, "id": "id-" + e["ticker"]} for e in events]
        with patch.object(self.process, "process_saved_event"):
            self.process.process_news({**self.article(["NVDA", "AMD"]), "content": "x" * 5000})
        events = self.save_events.call_args.args[0]
        self.assertTrue(all("raw_data" not in event for event in events))
        self.assertEqual(self.save_article.call_args.args[0]["raw_data"]["content"], "x" * 5000)

    def test_kill_during_snapshot_retry_keeps_the_attempt_and_propagates(self):
        class Killed(BaseException):
            pass
        event = {"id": "e", "ticker": "AAA", "awaiting_snapshot": True, "awaiting_signal": True,
                 "snapshot_attempts": 2, "next_snapshot_attempt_at": "2000-01-01T00:00:00Z"}
        with patch.object(self.process, "get_market_snapshot", side_effect=Killed()):
            with self.assertRaises(Killed):
                self.process.process_saved_event(event)
        self.attempt.assert_called_once_with(event)  # written before the provider call

    def test_kill_between_snapshot_and_signal_resumes_from_stored_snapshot(self):
        class Killed(BaseException):
            pass
        event = {"id": "e", "ticker": "AAA", "awaiting_snapshot": True, "awaiting_signal": True, "snapshot_attempts": 0}
        with (
            patch.object(self.process, "get_market_snapshot", return_value={"price": 1}) as provider,
            patch.object(self.process, "save_snapshot", return_value={"id": "s"}) as stored,
            patch.object(self.process, "score_signal", side_effect=Killed()),
        ):
            with self.assertRaises(Killed):
                self.process.process_saved_event(event)
        stored.assert_called_once()
        # The insert trigger cleared awaiting_snapshot; signal recovery resumes
        # from the stored snapshot without another provider request.
        resumed = {**event, "awaiting_snapshot": False}
        self.get_saved.return_value = {"id": "s", "price": 1}
        with (
            patch.object(self.process, "get_market_snapshot") as provider,
            patch.object(self.process, "score_signal", return_value={"score": 1}),
            patch.object(self.process, "save_signal") as signal,
        ):
            self.process.process_saved_event(resumed)
        provider.assert_not_called()
        signal.assert_called_once_with({"score": 1})

    def test_article_events_are_written_in_one_batch(self):
        self.save_events.side_effect = lambda events: [{**e, "id": "id-" + e["ticker"]} for e in events]
        with (
            patch.object(self.process, "save_event") as single,
            patch.object(self.process, "process_saved_event") as process,
        ):
            self.process.process_news(self.article(["NVDA", "AMD"]))
        self.save_events.assert_called_once()
        single.assert_not_called()
        self.assertEqual([c.args[0]["id"] for c in process.call_args_list], ["id-NVDA", "id-AMD"])

    def test_new_event_snapshot_skips_existence_lookup_and_attempt_write(self):
        with (
            patch.object(self.process, "get_market_snapshot", return_value={"price": 1}),
            patch.object(self.process, "save_snapshot", return_value={"id": "s"}),
        ):
            self.process.capture_snapshot({"id": "new", "ticker": "AMD", "snapshot_attempts": 0,
                                           "awaiting_snapshot": True,
                                           "next_snapshot_attempt_at": "2099-01-01T00:00:00Z"})
        self.get_saved.assert_not_called()
        self.attempt.assert_not_called()

    def test_retry_records_attempt_before_provider_call(self):
        calls = []
        self.attempt.side_effect = lambda event, error=None: calls.append(("attempt", error))
        with (
            patch.object(self.process, "get_market_snapshot", side_effect=lambda t: calls.append("http") or {"price": 1}),
            patch.object(self.process, "save_snapshot", return_value={"id": "s"}),
        ):
            self.process.capture_snapshot({"id": "old", "ticker": "AMD", "snapshot_attempts": 2,
                                           "awaiting_snapshot": True})
        self.assertEqual(calls, [("attempt", None), "http"])

    def test_first_attempt_failure_is_recorded_once(self):
        with patch.object(self.process, "get_market_snapshot", side_effect=ValueError()):
            with self.assertRaises(ValueError):
                self.process.capture_snapshot({"id": "new", "ticker": "AMD", "awaiting_snapshot": True})
        self.attempt.assert_called_once()
        self.assertEqual(self.attempt.call_args.args[1], "ValueError")

    def test_snapshot_insert_returns_row_without_rereading(self):
        repository = importlib.import_module("market_data.repository")
        db = MagicMock()
        upsert = db.table.return_value.upsert.return_value.execute
        with patch.object(repository, "supabase", db), patch.object(repository, "get_snapshot") as reread:
            upsert.return_value.data = [{"id": "inserted"}]
            self.assertEqual(repository.save_snapshot("event", {"price": 1})["id"], "inserted")
            reread.assert_not_called()
            upsert.return_value.data = []
            reread.return_value = {"id": "first"}
            self.assertEqual(repository.save_snapshot("event", {"price": 2})["id"], "first")
            reread.assert_called_once_with("event")

    def test_skipped_article_replay_resolves_existing_id(self):
        repository = importlib.import_module("news.repository")
        db = MagicMock()
        db.table.return_value.upsert.return_value.execute.return_value.data = []
        lookup = db.table.return_value.select.return_value.eq.return_value.eq.return_value.limit.return_value
        lookup.execute.return_value.data = [{"id": "existing"}]
        record = self.process.article_record(self.article())
        with patch.object(repository, "supabase", db):
            self.assertEqual(repository.save_article(record)["id"], "existing")

    def test_pipeline_stages_are_counted(self):
        from core import throughput
        throughput.take()
        event = {"id": "e", "ticker": "AAA", "awaiting_snapshot": True, "awaiting_signal": True, "snapshot_attempts": 0}
        with (
            patch.object(self.process, "get_market_snapshot", return_value={"price": 1}),
            patch.object(self.process, "save_snapshot", return_value={"id": "s"}),
            patch.object(self.process, "score_signal", return_value={}),
            patch.object(self.process, "save_signal", side_effect=[{"id": "sig"}, None]),
        ):
            self.process.process_saved_event(event)
            self.process.process_saved_event(event)
        self.assertEqual(throughput.take(), {"signals_unchanged": 1, "signals_written": 1, "snapshots_captured": 2})

    def test_skipped_event_replays_are_read_back(self):
        repository = importlib.import_module("news.repository")
        db = MagicMock()
        events = [{"provider": "alpaca", "provider_event_id": "1", "ticker": t} for t in ("AAA", "BBB")]
        db.table.return_value.upsert.return_value.execute.return_value.data = [{"id": "a", "ticker": "AAA"}]
        lookup = db.table.return_value.select.return_value.eq.return_value.eq.return_value.in_.return_value
        lookup.execute.return_value.data = [{"id": "b", "ticker": "BBB"}]
        with patch.object(repository, "supabase", db):
            self.assertEqual([row["id"] for row in repository.save_events(events)], ["a", "b"])
            db.table.return_value.select.return_value.eq.return_value.eq.return_value.in_.assert_called_once_with(
                "ticker", ["BBB"])
            self.assertNotIn("raw_data", db.table.return_value.select.call_args.args[0])
            lookup.execute.return_value.data = []
            with self.assertRaises(RuntimeError):
                repository.save_events(events)

    def test_written_events_need_no_read_back(self):
        repository = importlib.import_module("news.repository")
        db = MagicMock()
        db.table.return_value.upsert.return_value.execute.return_value.data = [{"id": "a", "ticker": "AAA"}]
        with patch.object(repository, "supabase", db):
            repository.save_event({"provider": "alpaca", "provider_event_id": "1", "ticker": "AAA"})
        db.table.return_value.select.assert_not_called()

    def test_unchanged_signal_returns_none(self):
        repository = importlib.import_module("signals.repository")
        db = MagicMock()
        db.table.return_value.upsert.return_value.execute.return_value.data = []
        with patch.object(repository, "supabase", db):
            self.assertIsNone(repository.save_signal({"news_event_id": "n", "score": 50}))

    def test_article_record_keeps_provider_revision_time(self):
        record = self.process.article_record({**self.article(), "updated_at": "2026-11-04T15:05:00Z"})
        self.assertEqual(record["provider_updated_at"], "2026-11-04T15:05:00Z")
        self.assertIsNone(self.process.article_record(self.article())["provider_updated_at"])

    def test_article_enrichment_runs_once_for_all_tickers(self):
        with (
            patch.object(self.process, "summarize", return_value="summary") as summarize,
            patch.object(self.process, "classify_event", return_value="earnings") as classify,
            patch.object(self.process, "save_event", side_effect=lambda e: {**e, "id": e["ticker"]}) as save,
            patch.object(self.process, "process_saved_event"),
        ):
            self.process.process_news(self.article(["NVDA", "AMD", "TSM", "INTC"]))
        self.assertEqual((summarize.call_count, classify.call_count), (1, 1))
        self.assertEqual({c.args[0]["event_type"] for c in save.call_args_list}, {"earnings"})
        self.assertEqual(self.save_article.call_args.args[0]["summary"], "summary")

    def test_article_failure_does_not_create_orphan_events(self):
        self.save_article.side_effect = ValueError("rejected")
        with patch.object(self.process, "save_event") as save:
            self.assertFalse(self.process.process_news(self.article()), "must be delivered again")
        save.assert_not_called()

    def test_result_tells_whether_a_redelivery_is_needed(self):
        with patch.object(self.process, "process_saved_event", side_effect=ValueError()):
            with patch.object(self.process, "save_event", side_effect=lambda e: {**e, "id": e["ticker"]}):
                self.assertTrue(self.process.process_news(self.article()), "stored events have their own retries")
            with patch.object(self.process, "save_event", side_effect=RuntimeError()):
                self.assertFalse(self.process.process_news(self.article()))
        self.assertTrue(self.process.process_news(None), "malformed articles are not retried")

    def test_backfilled_events_are_labelled(self):
        self.save_events.side_effect = lambda events: [{**e, "id": e["ticker"]} for e in events]
        with patch.object(self.process, "process_saved_event"):
            for recovered in (False, True):
                self.process.process_news(self.article(), recovered=recovered)
                self.assertEqual({e["recovered"] for e in self.save_events.call_args.args[0]}, {recovered})

    def snapshot(self, data):
        response = MagicMock()
        response.json.return_value = data
        with (
            patch.object(self.market.httpx, "get", return_value=response),
            patch.object(
                self.market, "get_features", return_value={"relative_volume": None}
            ),
        ):
            return self.market.get_market_snapshot("AMD")

    def test_missing_volume_stays_null(self):
        row = self.snapshot({"latestTrade": {"p": 123.5}, "dailyBar": None})
        self.assertEqual(row["price"], 123.5)
        self.assertIsNone(row["volume"])
        self.assertIsNone(row["relative_volume"])

    def test_zero_volume_is_valid(self):
        self.assertEqual(
            self.snapshot({"latestTrade": {"p": 1}, "dailyBar": {"v": 0}})["volume"], 0
        )

    def test_missing_and_nonfinite_prices_are_rejected(self):
        for price in (None, 0, -1, True, "123", float("nan"), float("inf")):
            with self.subTest(price=price), self.assertRaises(ValueError):
                self.snapshot({"latestTrade": {"p": price}})
        with self.assertRaises(ValueError):
            self.snapshot({"latestTrade": None})

    def test_stream_ignores_malformed_frames(self):
        class Socket:
            async def send(self, message):
                pass

            async def recv(self):
                return '[{"T":"success","msg":"authenticated"},{"T":"subscription","news":["*"]}]'

            async def __aiter__(self):
                for frame in ("bad json", "{}", "[null, 4]", '[{"T":"n","id":42}]'):
                    yield frame

        context = MagicMock()
        context.__aenter__.return_value = Socket()

        async def read():
            stream = self.stream.stream_news()
            try:
                return [await anext(stream)]
            finally:
                await stream.aclose()

        with (
            patch.object(self.stream.websockets, "connect", return_value=context),
            patch.object(self.stream, "record_status"),
        ):
            self.assertEqual(asyncio.run(read()), [{"T": "n", "id": 42}])


if __name__ == "__main__":
    unittest.main()
