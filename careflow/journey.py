"""Run the ten-step blueprint journey against built-in synthetic cases."""

import json
import subprocess
import sys
from datetime import datetime, timezone
from uuid import uuid4

SCENARIOS = ("routine", "clinical-review", "capacity-shortage")
STEPS = (
    ("first_contact", "communications"),
    ("triage", "triage"),
    ("earliest_suitable_offer", "scheduling"),
    ("live_wait", "communications"),
    ("arrival_and_streaming", "ae_flow"),
    ("parallel_diagnostics", "diagnostics"),
    ("bed_and_capacity", "capacity"),
    ("discharge_in_parallel", "discharge"),
    ("follow_up_confirmed", "communications"),
    ("write_back_and_learn", "safety"),
)

CASE = {
    "consent": True, "channel": "simulated_portal", "service": "synthetic_service",
    "staff_route": "synthetic_assessment", "arrival_minute": 50, "clock_minute": 75,
    "review_required": False, "available_beds": 2,
    "slots": [{"minute": 110, "service": "synthetic_service", "available": True},
              {"minute": 90, "service": "synthetic_service", "available": True},
              {"minute": 80, "service": "synthetic_service", "available": False}],
    "tests": ["synthetic-test-a", "synthetic-test-b"],
    "medicines_ready": True, "transport_ready": True, "care_ready": True,
    "staff_discharge_authorized": True,
}


class WorkerError(Exception):
    pass


def execute_task(agent, action, data):
    """Evaluate one worker task with only the data declared for that action."""
    if agent == "safety" and action == "approve":
        allowed = [step for step, _ in STEPS]
        return {"approved": data["consent"] is True and data["step"] in allowed
                and data["completed"] == allowed[:allowed.index(data["step"])]}

    if agent != dict(STEPS).get(action):
        raise ValueError("action is outside worker scope")

    if action == "first_contact":
        return {"channel": data["channel"], "identity": "synthetic_fixture"}
    if action == "triage":
        if data["review_required"]:
            return {"review": "clinician", "error_class": "E2"}
        return {"service": data["service"], "source": "synthetic_staff_assignment"}
    if action == "earliest_suitable_offer":
        candidates = [slot["minute"] for slot in data["slots"]
                      if slot["available"] and slot["service"] == data["service"]
                      and slot["minute"] >= data["clock_minute"]]
        if not candidates:
            return {"review": "scheduling_staff", "error_class": "E3"}
        return {"offer_minute": min(candidates)}
    if action == "live_wait":
        return {"wait_minutes": data["offer_minute"] - data["clock_minute"],
                "channel": data["channel"]}
    if action == "arrival_and_streaming":
        return {"staff_route": data["staff_route"],
                "elapsed_minutes": data["clock_minute"] - data["arrival_minute"]}
    if action == "parallel_diagnostics":
        return {"parallel_requests": [{"test": test, "status": "simulated_ready"}
                                     for test in data["tests"]]}
    if action == "bed_and_capacity":
        if data["available_beds"] < 1:
            return {"review": "capacity_staff", "error_class": "E3"}
        return {"beds_available": data["available_beds"]}
    if action == "discharge_in_parallel":
        checks = {key: data[key] for key in ("medicines_ready", "transport_ready",
                                            "care_ready", "staff_discharge_authorized")}
        if not all(checks.values()):
            return {"review": "ward_staff", "error_class": "E4", "checks": checks}
        return {"checks": checks, "readiness_confirmed": True}
    if action == "follow_up_confirmed":
        return {"channel": data["channel"], "follow_up": "simulated_confirmation"}
    return {"write_back": "simulated", "steps_recorded": len(data["completed"]) + 1}


def call_worker(agent, action, data):
    try:
        result = subprocess.run(
            [sys.executable, "-m", "careflow.journey", agent, action],
            input=json.dumps(data), capture_output=True, text=True, timeout=10, check=True,
        )
        response = json.loads(result.stdout)
        if not isinstance(response, dict):
            raise ValueError("invalid worker response")
        return response
    except (subprocess.SubprocessError, OSError, ValueError) as exc:
        raise WorkerError("worker did not return a valid result") from exc


def run_journey(scenario):
    if scenario not in SCENARIOS:
        raise ValueError("unknown synthetic scenario")
    case = dict(CASE)
    if scenario == "clinical-review":
        case["review_required"] = True
    if scenario == "capacity-shortage":
        case["available_beds"] = 0
    result = {"run_id": str(uuid4()), "mode": "simulation", "scenario": scenario,
              "status": "completed", "events": []}
    completed = []
    evidence = {}

    def record(step, agent, status, **details):
        result["events"].append({"at": datetime.now(timezone.utc).isoformat(),
                                 "step": step, "agent": agent, "status": status, **details})

    for step, agent in STEPS:
        inputs = {
            "first_contact": {"channel": case["channel"]},
            "triage": {key: case[key] for key in ("review_required", "service")},
            "earliest_suitable_offer": {
                "slots": case["slots"], "clock_minute": case["clock_minute"],
                "service": evidence.get("triage", {}).get("service"),
            },
            "live_wait": {**evidence.get("earliest_suitable_offer", {}),
                          "clock_minute": case["clock_minute"], "channel": case["channel"]},
            "arrival_and_streaming": {key: case[key] for key in
                                      ("staff_route", "clock_minute", "arrival_minute")},
            "parallel_diagnostics": {"tests": case["tests"]},
            "bed_and_capacity": {"available_beds": case["available_beds"]},
            "discharge_in_parallel": {key: case[key] for key in
                                      ("medicines_ready", "transport_ready", "care_ready",
                                       "staff_discharge_authorized")},
            "follow_up_confirmed": {"channel": case["channel"]},
            "write_back_and_learn": {"completed": completed},
        }
        active_agent = "safety"
        try:
            decision = call_worker("safety", "approve", {
                "consent": case["consent"], "step": step, "completed": completed,
            })
            if decision.get("approved") is not True:
                record(step, "safety", "escalated", error_class="E9", review="safety_staff")
                result["status"] = "escalated"
                break
            active_agent = agent
            response = call_worker(agent, step, inputs[step])
        except WorkerError:
            record(step, active_agent, "escalated", error_class="E5", review="operator")
            result["status"] = "escalated"
            break
        if "review" in response:
            record(step, agent, "escalated", **response)
            result["status"] = "escalated"
            break
        record(step, agent, "completed", evidence=response)
        completed.append(step)
        evidence[step] = response
    return result


if __name__ == "__main__":
    print(json.dumps(execute_task(*sys.argv[1:], json.load(sys.stdin))))
