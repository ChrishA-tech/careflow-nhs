import json
import subprocess
import sys
import unittest
from unittest.mock import patch

from careflow.journey import STEPS, WorkerError, call_worker, run_journey


class JourneyTests(unittest.TestCase):
    def test_routine_cli_hands_off_across_all_workers(self):
        result = subprocess.run(
            [sys.executable, "-m", "careflow", "journey", "routine"],
            capture_output=True, text=True, check=True,
        )
        journey = json.loads(result.stdout)
        self.assertEqual(journey["status"], "completed")
        events = journey["events"]
        self.assertEqual([(event["step"], event["agent"]) for event in events], list(STEPS))
        self.assertEqual(len({event["agent"] for event in events}), 8)
        self.assertEqual(events[2]["evidence"]["offer_minute"], 90)
        self.assertEqual(events[3]["evidence"]["wait_minutes"], 15)
        self.assertEqual(events[-1]["evidence"]["steps_recorded"], 10)

    def test_review_blocks_downstream_steps(self):
        journey = run_journey("clinical-review")
        self.assertEqual(journey["status"], "escalated")
        self.assertEqual(len(journey["events"]), 2)
        self.assertEqual(journey["events"][-1]["review"], "clinician")

    def test_capacity_shortage_blocks_discharge(self):
        journey = run_journey("capacity-shortage")
        self.assertEqual(journey["status"], "escalated")
        self.assertEqual(journey["events"][-1]["step"], "bed_and_capacity")
        self.assertEqual(journey["events"][-1]["review"], "capacity_staff")

    def test_worker_rejects_out_of_scope_action(self):
        with self.assertRaises(WorkerError):
            call_worker("capacity", "discharge_in_parallel", {})

    @patch("careflow.journey.call_worker", side_effect=WorkerError)
    def test_safety_worker_failure_stops_the_run(self, worker):
        journey = run_journey("routine")
        self.assertEqual(journey["status"], "escalated")
        self.assertEqual(journey["events"][0]["agent"], "safety")
        self.assertEqual(journey["events"][0]["error_class"], "E5")
        self.assertEqual(worker.call_count, 1)
