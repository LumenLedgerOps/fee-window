import csv
import io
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

    def test_sustained_p90_uses_deduplicated_history_and_flushes_end_run(self):
        self.data = json.loads(Path("fee-history.json").read_text())
        result = self.cli(
            "--history", "--sustained-p90", "220", "--min-ledgers", "2"
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(
            json.loads(result.stdout)["sustained_p90"],
            {
                "ceiling": 220,
                "min_ledgers": 2,
                "runs": [
                    {
                        "start_ledger": 10,
                        "end_ledger": 11,
                        "length": 2,
                        "peak_p90": 260,
                    }
                ],
            },
        )

    def test_sustained_p90_splits_on_missing_gaps_and_threshold(self):
        def observation(ledger, p90):
            distribution = {"p90": str(p90)} if p90 is not None else {"p50": "100"}
            return {
                "last_ledger": str(ledger),
                "last_ledger_base_fee": "100",
                "fee_charged": distribution,
            }

        self.data = [
            observation(8, 270),
            observation(2, 230),
            observation(3, 240),
            observation(4, 220),
            observation(5, 230),
            observation(6, 250),
            observation(7, None),
            observation(10, 280),
            observation(11, 180),
        ]
        result = self.cli(
            "--history", "--sustained-p90", "220", "--min-ledgers", "2"
        )
        self.assertEqual(result.returncode, 2)
        self.assertEqual(
            json.loads(result.stdout)["sustained_p90"]["runs"],
            [
                {
                    "start_ledger": 2,
                    "end_ledger": 3,
                    "length": 2,
                    "peak_p90": 240,
                },
                {
                    "start_ledger": 5,
                    "end_ledger": 6,
                    "length": 2,
                    "peak_p90": 250,
                },
            ],
        )

    def test_sustained_p90_without_run_exits_zero(self):
        self.data = json.loads(Path("fee-history.json").read_text())
        result = self.cli(
            "--history", "--sustained-p90", "300", "--min-ledgers", "2"
        )
        self.assertEqual(result.returncode, 0)
        self.assertEqual(
            json.loads(result.stdout)["sustained_p90"]["runs"], []
        )

    def test_sustained_p90_rejects_conflicting_duplicate(self):
        self.data = json.loads(Path("fee-history.json").read_text())
        self.data[-1]["fee_charged"]["p90"] = "231"
        result = self.cli(
            "--history", "--sustained-p90", "220", "--min-ledgers", "2"
        )
        self.assertEqual(result.returncode, 1)
        self.assertFalse(result.stdout)
        self.assertIn("conflicting fee_stats", result.stderr)

    def test_sustained_p90_options_require_history_and_both_values(self):
        for options in (
            ("--sustained-p90", "220", "--min-ledgers", "2"),
            ("--history", "--sustained-p90", "220"),
            ("--history", "--sustained-p90", "220", "--min-ledgers", "0"),
        ):
            result = self.cli(*options)
            with self.subTest(options=options):
                self.assertEqual(result.returncode, 2)
                self.assertFalse(result.stdout)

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

    def test_history_csv_rows_in_ledger_order(self):
        self.data = json.loads(Path("fee-history.json").read_text())
        result = self.cli("--history", "--csv")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = list(csv.reader(io.StringIO(result.stdout)))
        self.assertEqual(
            rows,
            [
                ["last_ledger", "p50_charged", "p50_above_base",
                 "p90_charged", "p90_above_base", "p99_charged", "p99_above_base"],
                ["9", "100", "0", "205", "105", "", ""],
                ["10", "", "", "230", "120", "300", "190"],
                ["11", "120", "0", "260", "140", "500", "380"],
            ],
        )
        # JSON stays the default without --csv.
        plain = self.cli("--history")
        self.assertEqual(json.loads(plain.stdout)["history"][0]["last_ledger"], 9)

    def test_history_csv_invalid_input_emits_no_partial_csv(self):
        self.data = json.loads(Path("fee-history.json").read_text())
        self.data[-1]["fee_charged"]["p90"] = "231"  # conflicting duplicate
        result = self.cli("--history", "--csv")
        self.assertEqual(result.returncode, 1)
        self.assertFalse(result.stdout)

    def test_history_csv_rejects_other_modes_and_alert_flags(self):
        self.data = json.loads(Path("fee-history.json").read_text())
        for options in (
            ("--csv",),
            ("--history", "--csv", "--sustained-p90", "220", "--min-ledgers", "2"),
            ("--history", "--csv", "--ceiling", "300"),
            ("--history", "--csv", "--testnet"),
        ):
            with self.subTest(options=options):
                result = self.cli(*options)
                self.assertEqual(result.returncode, 2)
                self.assertFalse(result.stdout)
