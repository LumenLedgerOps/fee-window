import json
import subprocess
import sys
import unittest
from pathlib import Path

import stellar_fee_window as app


class AnalysisTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("example.json").read_text())

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "report.py", *args],
            input=json.dumps(self.data),
            text=True,
            capture_output=True,
            check=False,
        )

    def test_excess(self):
        self.assertEqual(
            app.check_ceiling(app.analyze(self.data), 200)["excess"], {"p90": 5}
        )

    def test_boundary(self):
        self.assertEqual(self.cli("--ceiling", "205").returncode, 0)
        result = self.cli("--ceiling", "204")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(json.loads(result.stdout)["excess"], {"p90": 1})

    def test_missing_percentiles(self):
        self.assertEqual(
            app.check_ceiling(app.analyze(self.data), 0)["excess"], {"p90": 205}
        )

    def test_conflicting_options(self):
        self.assertFalse(
            self.cli("--ceiling", "1", "--baseline", "example.json").stdout
        )
