import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from oslab.workload import load


ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "campus.json"


class ValidationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "workload.json"
        self.workload = json.loads(SAMPLE.read_text(encoding="utf-8"))

    def check_invalid(self, field):
        self.path.write_text(json.dumps(self.workload), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, field):
            load(self.path)

    def test_zero_quantum(self):
        self.workload["cpu"]["quantum"] = 0
        self.check_invalid(r"cpu\.quantum")

    def test_duplicate_process_id(self):
        jobs = self.workload["cpu"]["processes"]
        jobs[1]["id"] = jobs[0]["id"]
        self.check_invalid("unique IDs")

    def test_excessive_round_robin_trace(self):
        self.workload["cpu"]["processes"][0]["burst"] = 100_000
        self.check_invalid("20,000 Round Robin slices")

    def test_zero_frames_and_boolean_integer(self):
        for value in (0, True):
            with self.subTest(value=value):
                self.workload["memory"]["frames"] = value
                self.check_invalid(r"memory\.frames")

    def test_empty_reference_string(self):
        self.workload["memory"]["references"] = []
        self.check_invalid(r"memory\.references")

    def test_ragged_deadlock_matrix(self):
        self.workload["deadlock"][0]["request"][1] = [0]
        self.check_invalid(r"deadlock\[0\]\.request\[1\]")

    def test_request_exceeds_remaining_claim(self):
        self.workload["deadlock"][0]["request"][0] = [2, 0]
        self.check_invalid(r"allocation \+ request <= maximum <= total")

    def test_out_of_range_cylinder(self):
        self.workload["disk"]["requests"] = [200]
        self.check_invalid(r"disk\.requests\[0\]")


class CliTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.output = Path(folder.name) / "test reports"

    def run_cli(self, *arguments, typed=None):
        return subprocess.run([sys.executable, "-m", "oslab", "--output", str(self.output), *arguments],
                              input=typed, cwd=ROOT, capture_output=True, text=True, timeout=15)

    def test_batch_publishes_consistent_reports_and_log(self):
        process = self.run_cli("--batch")
        self.assertEqual(process.returncode, 0, process.stderr)
        result_folders = list(self.output.glob("run-*"))
        self.assertEqual(len(result_folders), 1)
        run = result_folders[0]
        trace = json.loads((run / "traces.json").read_text(encoding="utf-8"))
        self.assertEqual(list(trace["results"]), ["cpu", "memory", "deadlock", "disk"])
        with (run / "summary.csv").open(encoding="utf-8", newline="") as stream:
            rows = list(csv.DictReader(stream))
        hits = next(row for row in rows if row["algorithm_or_scenario"] == "OPT" and row["metric"] == "hits")
        self.assertEqual(hits["value"], "5")
        self.assertIn("[idle]", (run / "traces.txt").read_text(encoding="utf-8"))
        self.assertIn("exported directory", (self.output / "activity.log").read_text(encoding="utf-8"))

    def test_invalid_json_fails_cleanly_without_a_report(self):
        invalid = self.output.parent / "broken workload.json"
        invalid.write_text("{invalid", encoding="utf-8")
        process = self.run_cli("--batch", "--workload", str(invalid))
        self.assertEqual(process.returncode, 1)
        self.assertIn("Error:", process.stderr)
        self.assertNotIn("Traceback", process.stderr)
        self.assertEqual(list(self.output.glob("run-*")), [])
        self.assertIn("ERROR", (self.output / "activity.log").read_text(encoding="utf-8"))

    def test_menu_recovers_and_loads_alternate_workload(self):
        process = self.run_cli(typed="x\n6\nmissing.json\n6\ndata/campus_4_frames.json\n2\n0\n")
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("Select a number from 0 to 6", process.stderr)
        self.assertIn("missing.json", process.stderr)
        self.assertIn("Loaded Campus workload / 4 frames", process.stdout)
        self.assertIn("4 frames | 12 references", process.stdout)
        self.assertIn("Session complete.", process.stdout)

    def test_module_filter_and_repeated_exports(self):
        for _ in range(2):
            process = self.run_cli("--batch", "--module", "disk")
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertNotIn("CPU scheduling", process.stdout)
        self.assertEqual(len(list(self.output.glob("run-*"))), 2)
