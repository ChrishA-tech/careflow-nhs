import json
import unittest
from unittest.mock import patch

from careflow import orchestration
from careflow.__main__ import DATA, read_baseline, read_catalogue

NAMES = {
    skill["id"]: skill["name"]
    for group in read_catalogue() for skill in group["skills"]
}


def baseline():
    return read_baseline(DATA / "waiting_times.csv")


class OrchestrationTests(unittest.TestCase):
    def test_report_uses_verified_snapshot(self):
        result = orchestration.run("waiting-times", NAMES, baseline)
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["events"][1]["evidence"], baseline())

    @patch.dict("os.environ", {"OPENAI_API_KEY": "test-key"})
    @patch("careflow.orchestration.request_json")
    def test_model_plan_and_sandbox_use_separate_requests(self, request_json):
        steps = ["CF-01-001", "CF-11-022"]
        request_json.side_effect = [
            {"choices": [{"finish_reason": "stop", "message": {
                "content": json.dumps({"steps": steps}),
            }}]},
            {"resourceType": "Patient", "id": orchestration.PDS_ID, "name": ["fixture"]},
        ]
        result = orchestration.run("integration-check", NAMES, baseline, "test-model")
        self.assertEqual(result["status"], "completed")
        self.assertEqual([event["skill"] for event in result["events"][1:]], steps)
        model_request, pds_request = [call.args[0] for call in request_json.call_args_list]
        self.assertEqual(model_request.full_url, orchestration.OPENAI_URL)
        self.assertNotIn(orchestration.PDS_ID, model_request.data.decode())
        self.assertEqual(pds_request.full_url, orchestration.PDS_URL)
        self.assertIsNone(pds_request.get_header("Authorization"))
        self.assertNotIn("name", result["events"][1]["evidence"])

    @patch("careflow.orchestration.llm_plan", return_value=["CF-03-001"])
    def test_unapproved_plan_is_blocked_before_any_skill(self, _plan):
        def unexpected():
            self.fail("blocked plan executed a skill")

        result = orchestration.run("waiting-times", NAMES, unexpected, "test-model")
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["events"][0]["error_class"], "E7")
        self.assertEqual(len(result["events"]), 1)

    @patch("careflow.orchestration.request_json", return_value={"resourceType": "OperationOutcome"})
    def test_bad_sandbox_response_preserves_successful_step(self, _request):
        result = orchestration.run("integration-check", NAMES, baseline)
        self.assertEqual(result["status"], "degraded")
        self.assertEqual(result["events"][1]["evidence"]["metrics"], 5)
        self.assertEqual(result["events"][2]["error_class"], "E5")
