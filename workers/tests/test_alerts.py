import importlib
import sys
import tempfile
import unittest
from email import message_from_bytes, policy
from pathlib import Path
from types import ModuleType
from unittest.mock import MagicMock, patch

ALERT = {"alert_id": "a1", "signal_id": "s1", "attempt": 1, "recipient": "ana@example.com", "watchlist": "Tech", "unsubscribe_token": "tok"}


class Queue:
    """claim_alerts and finish_alert, reduced to one waiting alert."""
    def __init__(self):
        self.alert, self.finished = dict(ALERT), []

    def rpc(self, name, arguments):
        result = MagicMock()
        if name == "claim_alerts":
            done = any(error is None for _attempt, error in self.finished)
            result.execute.return_value.data = [] if done else [{**self.alert, "attempt": len(self.finished) + 1}]
        else:
            result.execute.side_effect = lambda: self.finished.append((arguments["attempt"], arguments["error"]))
        return result


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        repository = ModuleType("news.repository")
        self.queue = repository.supabase = Queue()
        modules = patch.dict(sys.modules, {"news.repository": repository})
        modules.start()
        self.addCleanup(modules.stop)
        sys.modules.pop("alerts.delivery", None)
        self.module = importlib.import_module("alerts.delivery")
        self.addCleanup(sys.modules.pop, "alerts.delivery", None)
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.outbox = Path(folder.name) / "outbox"
        settings = patch.multiple(self.module.settings, alert_outbox_path=str(self.outbox), public_base_url="https://horizon.example/")
        settings.start()
        self.addCleanup(settings.stop)

    def test_message_holds_only_our_own_fields(self):
        self.module.deliver_due()
        message = message_from_bytes((self.outbox / "a1.eml").read_bytes(), policy=policy.default)
        self.assertEqual(message["To"], "ana@example.com")
        self.assertEqual(message["List-Unsubscribe"], "<https://horizon.example/unsubscribe#tok>")
        self.assertEqual(message.get_content(), (
            'A new signal matches your watchlist "Tech".\n\nSee the signal: https://horizon.example/signals/s1\n\n'
            "Horizon trades on paper only. This is not investment advice.\n\nStop these messages: https://horizon.example/unsubscribe#tok\n"))

    def test_failure_is_retried_without_a_second_message(self):
        real = self.module.os.link
        for failure in (lambda *_: (_ for _ in ()).throw(TimeoutError("ana@example.com")),  # nothing was written
                        lambda *paths: (real(*paths), (_ for _ in ()).throw(ConnectionError()))):  # written, then lost the answer
            with patch.object(self.module.os, "link", failure):
                self.assertEqual(self.module.deliver_due(), 1)
        self.module.deliver_due()
        self.assertEqual(self.queue.finished, [(1, "TimeoutError"), (2, "ConnectionError"), (3, None)])
        self.assertEqual([path.name for path in self.outbox.iterdir()], ["a1.eml"])
        self.assertEqual(self.module.deliver_due(), 0)

    def test_no_code_can_send_real_mail(self):
        source = Path(self.module.__file__).read_text()
        for name in ("smtplib", "httpx", "requests", "socket"):
            self.assertNotIn(name, source)

    def test_delivery_is_off_by_default(self):
        from config import Settings
        self.assertFalse(Settings.model_fields["alert_delivery_enabled"].default)


if __name__ == "__main__":
    unittest.main()
