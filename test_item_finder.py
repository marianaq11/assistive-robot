"""Exercise the command line without touching anyone's saved locations."""

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class ItemFinderTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.script = shutil.copy(Path(__file__).with_name("item_finder.py"), folder.name)

    def run_cli(self, *args):
        # Each command starts a fresh process, just like running it in a terminal.
        return subprocess.check_output([sys.executable, self.script, *args], text=True).strip()

    def test_unknown_item(self):
        self.assertEqual(self.run_cli("keys"), "No location recorded for keys yet.")

    def test_latest_location_survives_restart(self):
        items = ["keys", "wallet", "glasses", "phone", "pen",
                 "book", "watch", "mug", "hat", "bus pass"]
        for item in items:
            self.run_cli(item, "--seen", "kitchen table")
        for item in items[:5]:
            self.run_cli(item.upper(), "--seen", "hall shelf")

        for item in items:
            with self.subTest(item=item):
                expected = "hall shelf" if item in items[:5] else "kitchen table"
                self.assertEqual(self.run_cli(item), f"{item} — last seen: {expected}")
