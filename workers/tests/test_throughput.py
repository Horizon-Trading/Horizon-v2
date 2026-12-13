import unittest

from core import throughput


class ThroughputTests(unittest.TestCase):
    def setUp(self):
        throughput.take()

    def test_counts_accumulate_and_reset_per_window(self):
        throughput.count("articles_received")
        throughput.count("events_saved", 3)
        throughput.count("articles_received")
        self.assertEqual(throughput.take(), {"articles_received": 2, "events_saved": 3})
        self.assertEqual(throughput.take(), {})

    def test_completed_cycles_are_counted_and_skipped_ones_are_not(self):
        from core.runtime import run_exclusive
        self.assertTrue(run_exclusive("unit", lambda: None))
        self.assertEqual(throughput.take(), {"cycles.unit": 1})
        with self.assertRaises(RuntimeError):
            run_exclusive("unit", lambda: (_ for _ in ()).throw(RuntimeError()))
        self.assertEqual(throughput.take(), {})
