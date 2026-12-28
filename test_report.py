import json
import unittest
from pathlib import Path

from report import analyze


class ReportTest(unittest.TestCase):
    def test_example(self):
        data = json.loads(Path("example.json").read_text())
        self.assertEqual(analyze(data), {"p90": {"charged": 205, "above_base": 105}})

    def test_missing_fields(self):
        with self.assertRaises(KeyError):
            analyze({})
