import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from careflow.__main__ import DATA


class CliTests(unittest.TestCase):
    def command(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "careflow", *args],
            capture_output=True, text=True, check=False,
        )

    def test_check(self):
        result = self.command("check")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("5 NHS metrics, 12 groups, 330 skills", result.stdout)

    def test_baseline_preserves_reported_values_and_calculates_gaps(self):
        result = self.command("baseline")
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = json.loads(result.stdout)
        self.assertEqual([row["value"] for row in rows], ["7.4", "65.8", "12.2", "74.0", "57840"])
        self.assertEqual([row["gap_pp"] for row in rows if "gap_pp" in row], ["-26.2", "-21.0"])

    def test_catalogue_group(self):
        result = self.command("catalogue", "--group", "04")
        self.assertEqual(result.returncode, 0, result.stderr)
        groups = json.loads(result.stdout)
        self.assertEqual([group["id"] for group in groups], ["04"])
        self.assertEqual(len(groups[0]["skills"]), 30)

    def test_invalid_input_fails_with_useful_error(self):
        with (DATA / "waiting_times.csv").open(newline="") as source:
            header, row, *_ = list(csv.reader(source))
        with tempfile.TemporaryDirectory() as directory:
            snapshot = Path(directory) / "invalid.csv"
            with snapshot.open("w", newline="") as target:
                csv.writer(target).writerows([header, row, row])
            result = self.command("check", "--input", str(snapshot))
        self.assertEqual(result.returncode, 1)
        self.assertIn("line 3: duplicate metric", result.stderr)
