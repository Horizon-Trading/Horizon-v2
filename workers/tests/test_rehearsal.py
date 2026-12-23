import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "rehearse_beta.py"


class RehearsalTests(unittest.TestCase):
    def test_only_test_systems_are_accepted(self):
        spec = importlib.util.spec_from_file_location("rehearse_beta", SCRIPT)
        script = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(script)
        for host in ("localhost", "127.0.0.1", "staging.horizon.example", "horizon-staging.example.com", "app.test.example.com"):
            self.assertTrue(script.is_test_host(host), host)
        for host in (None, "", "horizon.example", "horizon.dev", "latest.example.com", "contest.example.com"):
            self.assertFalse(script.is_test_host(host), host)


if __name__ == "__main__":
    unittest.main()
