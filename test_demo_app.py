"""Exercise the actual localhost entry point as a fresh subprocess."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class WebDemoTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.db = Path(self.folder.name, "demo.sqlite3")
        self.process = None
        self.addCleanup(self.stop)
        self.start()

    def start(self):
        self.process = subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name("demo_app.py")),
             "--db", str(self.db), "--port", "0"],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        line = self.process.stdout.readline()
        self.url = re.search(r"http://127\.0\.0\.1:\d+", line).group() + "/"
        self.csrf = re.search(r'name="csrf" value="([^"]+)"', self.get()).group(1)

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=5)
        if self.process and self.process.stdout:
            self.process.stdout.close()

    def get(self):
        with urlopen(self.url, timeout=5) as response:
            return response.read().decode()

    def action(self, action, status=200, headers=None, **params):
        data = urlencode({"csrf": self.csrf, "action": action, **params}).encode()
        request = Request(self.url, data=data, headers=headers or {})
        try:
            with urlopen(request, timeout=5) as response:
                self.assertEqual(response.status, status)
                return response.read().decode()
        except HTTPError as response:
            self.assertEqual(response.code, status)
            return response.read().decode()

    @staticmethod
    def candidate(page):
        return re.search(r'name="candidate" value="([^"]+)"', page).group(1)

    def test_review_save_restart_lookup(self):
        self.assertIn("Software simulation", self.get())
        page = self.action("simulate", scene="keys")
        self.assertIn("95%", page)
        self.assertIn("Nothing has been saved", page)
        candidate = self.candidate(page)
        self.assertIn("No confirmed location", self.action("lookup", label="HOUSE KEYS"))
        self.assertIn("Saved sample", self.action("confirm", candidate=candidate,
                                                label="house keys", location="entryway"))
        self.stop()
        self.start()
        result = self.action("lookup", label="HOUSE KEYS")
        self.assertIn("entryway", result)
        self.assertIn("last confirmed seen", result)
        self.assertIn("UTC", result)
        self.assertIn("It may have moved", result)

    def test_reject_and_low_confidence_cannot_change_record(self):
        self.action("manual", label="house keys", location="original")
        candidate = self.candidate(self.action("simulate", scene="keys"))
        self.assertIn("No saved record was changed", self.action("reject", candidate=candidate))
        self.assertIn("original", self.action("lookup", label="HOUSE KEYS"))
        low = self.action("simulate", scene="uncertain")
        self.assertIn("Too uncertain to save", low)
        self.assertNotIn("Confirm and save sample", low)
        self.assertIn("too uncertain", self.action("confirm", status=400, candidate=self.candidate(low),
                                                  label="house keys", location="wrong"))
        self.assertIn("original", self.action("lookup", label="HOUSE KEYS"))
        self.assertIn("Nothing was saved", self.action("simulate", scene="none"))

    def test_form_validation_html_escaping_and_forget(self):
        self.assertIn("Enter a location", self.action("manual", status=400, label="keys", location=" "))
        self.action("manual", label="<script>alert(1)</script>", location="a < b")
        page = self.action("lookup", label="<script>alert(1)</script>")
        self.assertNotIn("<script>", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("a &lt; b", page)
        self.assertIn("forgotten", self.action("forget", label="<script>alert(1)</script>"))
        self.assertIn("No confirmed location", self.action("lookup", label="<script>alert(1)</script>"))

    def test_csrf_and_origin_rejected(self):
        self.assertIn("expired local form", self.action("manual", status=403, csrf="wrong",
                                                       label="keys", location="wrong"))
        self.assertIn("Origin not allowed", self.action("manual", status=403,
            headers={"Origin": "https://evil.example"}, label="keys", location="wrong"))
        self.assertIn("No confirmed location", self.action("lookup", label="keys"))


if __name__ == "__main__":
    unittest.main()
