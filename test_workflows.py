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

    def test_ledger_ordered_history_and_adjacent_deltas(self):
        self.data = json.loads(Path("fee-history.json").read_text())
        expected = report.analyze_history(self.data)
        entries = expected["history"]
        self.assertEqual([entry["last_ledger"] for entry in entries], [9, 10, 11])
        self.assertIsNone(entries[0]["change"])
        self.assertNotIn("p99", entries[0]["percentiles"])
        self.assertNotIn("p50", entries[1]["percentiles"])
        for before, after in zip(entries, entries[1:]):
            self.assertEqual(
                after["change"],
                report.compare(before["percentiles"], after["percentiles"]),
            )
        self.assertEqual(
            entries[1]["change"]["delta"]["p90"],
            {"charged": 25, "above_base": 15},
        )
        self.assertEqual(entries[1]["change"]["only_before"], ["p50"])
        self.assertEqual(entries[1]["change"]["only_after"], ["p99"])
        self.assertEqual(
            json.loads(self.cli("--history").stdout),
            expected,
        )

    def test_conflicting_duplicate_history_observation(self):
        self.data = json.loads(Path("fee-history.json").read_text())
        self.data[-1]["fee_charged"]["p90"] = "231"
        with self.assertRaisesRegex(ValueError, "conflicting fee_stats"):
            report.analyze_history(self.data)

    def test_conflicting_unreported_percentile_in_history(self):
        self.data = json.loads(Path("fee-history.json").read_text())
        self.data[2]["fee_charged"]["p75"] = "220"
        self.data[3]["fee_charged"]["p75"] = "221"
        with self.assertRaisesRegex(ValueError, "conflicting fee_stats"):
            report.analyze_history(self.data)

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
