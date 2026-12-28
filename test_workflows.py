import json
import subprocess
import sys
import unittest
from pathlib import Path

import report


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("example.json").read_text())
        self.rows = self.data.get("_embedded", {}).get("records", [])

    def cli(self, *args):
        return subprocess.run(
            [sys.executable, "report.py", *args],
            check=False,
            input=json.dumps(self.data),
            text=True,
            capture_output=True,
        )

    def test_invalid_input_writes_no_report(self):
        self.data = {}
        result = self.cli()
        self.assertEqual(result.returncode, 1)
        self.assertFalse(result.stdout)
        self.assertNotIn("Traceback", result.stderr)

    def test_changing_base(self):
        self.data = json.loads(Path("workflow.json").read_text())
        output = json.loads(self.cli("--baseline", "example.json").stdout)
        self.assertEqual(output["delta"]["p90"], {"charged": 55, "above_base": 35})
        self.assertEqual(output["only_after"], ["p50", "p99"])

    def test_percentile_validation(self):
        for values in ({"p50": "500", "p99": "200"}, {}, {"p90": -1}, {"p90": 2.3}):
            self.data["fee_charged"] = values
            with self.assertRaises(ValueError):
                report.analyze(self.data)

    def test_disjoint(self):
        with self.assertRaises(ValueError):
            report.compare({"p50": {}}, {"p99": {}})

    def test_zero_base(self):
        self.data["last_ledger_base_fee"] = "0"
        with self.assertRaises(ValueError):
            report.analyze(self.data)
