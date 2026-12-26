from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest

from robot_memory import ItemMemory, Observation, SimulatedDetector


class MemoryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name, "memory.db")
        self.memory = ItemMemory(self.path)
        self.detector = SimulatedDetector()

    def test_manual_casefold_persistence_and_latest(self):
        first = self.memory.record_manual(" House Keys ", " kitchen table ")
        self.assertEqual(first.observation.label, "House Keys")
        reopened = ItemMemory(self.path)
        self.assertEqual(reopened.lookup("house keys").observation.location, "kitchen table")
        reopened.record_manual("HOUSE KEYS", "entryway shelf")
        self.assertEqual(ItemMemory(self.path).lookup("House Keys").observation.location, "entryway shelf")
        self.assertEqual(len(reopened.recent()), 1)
        self.assertIsNone(reopened.lookup("wallet"))

    def test_simulation_does_not_write_until_confirmation(self):
        candidate = self.detector.detect("keys")[0]
        self.assertEqual(candidate.confidence, 0.95)
        self.assertEqual(candidate.source, "simulated")
        self.assertIsNone(self.memory.lookup("house keys"))
        self.memory.confirm(candidate, label="my keys", location="cabinet")
        record = ItemMemory(self.path).lookup("MY KEYS")
        self.assertEqual(record.observation.source, "corrected simulation")
        self.assertEqual(record.observation.location, "cabinet")
        self.assertEqual(record.observation.observed_at, candidate.observed_at)
        self.assertIsNone(self.memory.lookup("house keys"))

    def test_no_or_low_confidence_cannot_overwrite(self):
        self.memory.record_manual("house keys", "safe location")
        candidate = self.detector.detect("uncertain")[0]
        with self.assertRaises(ValueError):
            self.memory.confirm(candidate)
        self.assertEqual(self.detector.detect("none"), [])
        self.assertEqual(self.memory.lookup("HOUSE KEYS").observation.location, "safe location")

    def test_invalid_observations_do_not_mutate(self):
        original = self.memory.record_manual("house keys", "safe location")
        for invalid in [-1, 1.01, float("nan"), float("inf"), None, True, "0.5"]:
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                Observation("house keys", "replacement", invalid, datetime.now(timezone.utc), "simulated")
        for label, loc in [("", "storage"), ("keys", " "), ("x" * 121, "storage"), ("keys", "a\nb")]:
            with self.subTest(label=label, location=loc), self.assertRaises(ValueError):
                self.memory.record_manual(label, loc)
        self.assertEqual(self.memory.lookup("house keys"), original)

    def test_stale_candidate_cannot_overwrite_newer_record(self):
        old = Observation("house keys", "stale", .9, datetime.now(timezone.utc)-timedelta(minutes=3), "simulated")
        self.memory.record_manual("HOUSE KEYS", "new")
        with self.assertRaisesRegex(ValueError, "newer confirmed"):
            self.memory.confirm(old)
        self.assertEqual(self.memory.lookup("house keys").observation.location, "new")

    def test_forget(self):
        self.memory.record_manual("glasses", "desk")
        self.assertTrue(self.memory.forget("GLASSES"))
        self.assertIsNone(self.memory.lookup("glasses"))
        self.assertFalse(self.memory.forget("glasses"))


if __name__ == "__main__":
    unittest.main()
