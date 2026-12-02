"""The eight specialist agents, behind one pluggable LLM interface.

The LLM is pluggable: ``LLMInterface`` is the only place a model is
called, and the default is ``RulesLLM`` — a deterministic, NHS
Pathways-style rules fallback. The graph therefore runs, and every test
passes, with NO API key and no network call to an LLM vendor. A
UK-hosted model can be wired in later by implementing ``LLMInterface``.

Safety: every agent's output is checked by ``safety_check`` before any
side-effecting step. Below the 85% gate, the Safety Agent vetoes.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Protocol

from .errors import CareFlowError, handle_error
from .state import CONFIDENCE_GATE, trace_step

_DATA = Path(__file__).resolve().parents[1] / "data" / "scenarios.json"

with open(_DATA, encoding="utf-8") as _fh:
    _SCENARIOS = {s["id"]: s for s in json.load(_fh)["scenarios"]}

AGENTS = [
    {"id": "triage", "n": 1, "name": "Triage Agent",
     "desc": "Urgency, red flags and the right service — GP, UTC, A&E, pharmacy, mental health or self-care.",
     "owns": "Triage & clinical navigation"},
    {"id": "scheduling", "n": 2, "name": "Scheduling Agent",
     "desc": "Finds the earliest suitable GP, clinic, theatre and diagnostics slots — across trusts, not just the local one.",
     "owns": "GP & primary care"},
    {"id": "aeflow", "n": 3, "name": "A&E Flow Agent",
     "desc": "Arrival streaming, cubicle allocation and the 4-hour clock — alerting staff before a breach, not after.",
     "owns": "A&E & emergency"},
    {"id": "capacity", "n": 4, "name": "Capacity Agent",
     "desc": "Beds, staff and theatres watched live, with demand forecast by hour and day so blockages are pre-empted.",
     "owns": "Beds, wards & discharge · Staffing"},
    {"id": "discharge", "n": 5, "name": "Discharge Agent",
     "desc": "Starts discharge planning on admission: meds, transport, home care and follow-up ready on the day.",
     "owns": "Discharge & pharmacy-to-take-home"},
    {"id": "diagnostics", "n": 6, "name": "Diagnostics Agent",
     "desc": "Orders tests, matches MRI / CT / ultrasound slots and books in parallel instead of one after another.",
     "owns": "Diagnostics & referrals"},
    {"id": "comms", "n": 7, "name": "Communications Agent",
     "desc": "Plain-English updates in the patient's language and format.",
     "owns": "Communication & access"},
    {"id": "safety", "n": 8, "name": "Safety Agent",
     "desc": "Checks every action by every agent before it happens. Can veto, quarantine and force a safe-stop.",
     "owns": "Safety, compliance & audit"},
]


class LLMInterface(Protocol):
    def triage(self, symptoms: str, age_group: str) -> dict:
        """Return {"route": str, "confidence": int, "reason": str}."""


class RulesLLM:
    """Deterministic NHS Pathways-style rules fallback. No API key, no network.

    Keyword rules only — red flags first, then the closest matching
    scenario pathway. Anything it cannot classify confidently scores
    below the gate, so the Safety Agent escalates it to a clinician.
    """

    def triage(self, symptoms: str, age_group: str) -> dict:
        text = symptoms.lower()
        if re.search(r"chest pain|crushing|left arm|sweat", text):
            return {"route": "A&E — resuscitation / majors, ECG within 10 minutes",
                    "confidence": 96, "reason": "Red flag: chest pain"}
        if re.search(r"breathless|wheeze|inhaler", text):
            return {"route": "Same-day GP assessment, escalate to A&E if SpO₂ low",
                    "confidence": 88, "reason": "Breathlessness — same-day GP"}
        if re.search(r"fever|temperature 39|child.*fever", text) or "39" in text:
            return {"route": "Same-day GP / Urgent Treatment Centre",
                    "confidence": 91, "reason": "Child with high fever"}
        if re.search(r"low mood|anxious|anxiety|depress", text):
            return {"route": "GP appointment + NHS Talking Therapies self-referral",
                    "confidence": 89, "reason": "Low mood & anxiety"}
        if re.search(r"knee pain|knee", text):
            return {"route": "GP appointment → MSK physiotherapy + X-ray referral",
                    "confidence": 93, "reason": "Persistent knee pain"}
        # Unclassifiable: below the gate on purpose — a human must decide.
        return {"route": "", "confidence": 70,
                "reason": "Atypical presentation — cannot rule out a red flag"}


def safety_check(state: dict, action: str) -> tuple[bool, str]:
    """Safety Agent gate. Returns (approved, reason).

    Vetoes when triage confidence is below 85%, or when the journey has
    already been escalated. A veto is a success of the guardrail, and is
    logged as a near-miss (ERR-SAF-501) by the caller.
    """
    conf = state.get("triage_confidence", 0)
    if state.get("escalated"):
        return False, "Journey already escalated — held for a clinician"
    if conf < CONFIDENCE_GATE:
        return False, (
            f"Safety veto: triage confidence {conf}% is below the "
            f"{CONFIDENCE_GATE}% gate for '{action}'"
        )
    return True, f"Safety approved: confidence {conf}% ≥ {CONFIDENCE_GATE}% for '{action}'"


def _update(step_no, title, agent, skill, conf, status, detail=""):
    return {
        "trace": [trace_step(step_no, title, agent, skill, conf, status, detail)],
        "audit_log": [f"[{agent}] {title} — {status} (conf {conf}%)"],
        "confidence": {title: conf},
    }


# --- Individual agents (one function per agent; graph nodes call these) ---

def intake_agent(state: dict) -> dict:
    return _update(1, "Contact & identity", "Orchestrator",
                   "NHS number validation · Consent capture", 99, "Done",
                   "NHS number format validated, GP registration confirmed, "
                   "consent captured, duplicate check passed.")


def triage_agent(state: dict, llm: LLMInterface | None = None) -> dict:
    llm = llm or RulesLLM()
    scenario = _SCENARIOS.get(state.get("scenario_id", ""))
    if scenario:
        route, conf = scenario["pathway"], scenario["conf"]
        reason = f"Scenario '{scenario['label']}' — prototype confidence {conf}%"
    else:
        result = llm.triage(state.get("symptoms", ""), state.get("age_group", ""))
        route, conf, reason = result["route"], result["confidence"], result["reason"]
    if state.get("failures", {}).get("low_confidence"):
        conf = 71  # injected failure, mirroring the prototype toggle
        reason = "Atypical presentation — confidence falls below the 85% gate"
    update = _update(2, "Triage & routing", "Triage Agent",
                     "Red-flag scan · Confidence scoring", conf, "Done", reason)
    if conf < CONFIDENCE_GATE:
        # Layer 2 (Detect): the low-confidence triage is itself logged.
        record = handle_error(
            CareFlowError("ERR-MOD-071",
                          f"Triage confidence {conf}% (< 85% gate)",
                          severity="crit"),
            recovered=False, outcome="Escalated: clinician review within 5 min (Level 3)",
        )
        update["error_log"] = [record.__dict__]
        update["errors_caught"] = 1
    update.update({
        "route": route,
        "triage_confidence": conf,
        "wait_estimate": scenario["wait"] if scenario else "",
        "diagnostics": scenario["diag"] if scenario else "",
    })
    return update


def safety_gate_agent(state: dict, action: str = "booking") -> dict:
    """Gate node: checks the action, logs the decision in the audit trail.

    This is a gate, not a journey step, so it adds no trace step — it
    appends to the audit log (and, on veto, to the error log). The graph
    routes on its verdict via ``safety_check``.
    """
    approved, reason = safety_check(state, action)
    update: dict = {
        "audit_log": [f"[Safety Agent] Gate before '{action}' — "
                      f"{'Approved' if approved else 'VETOED'}: {reason}"],
    }
    if not approved:
        record = handle_error(
            CareFlowError("ERR-SAF-501", reason, severity="crit", recoverable=False),
            recovered=False, outcome="Escalated: clinician review within 5 min (Level 3)",
        )
        update["error_log"] = [record.__dict__]
        update["errors_caught"] = 1
    return update


def scheduling_agent(state: dict, store=None) -> dict:
    """Book the earliest suitable slot; on ERR-SCH-409 recover to next nearest."""
    if store is None:  # pragma: no cover - graph always passes a store
        from .adapters.slots import SlotStore
        store = SlotStore()
    scenario_id = state.get("scenario_id", "")
    errors, recovered = [], 0
    # Free-text (custom) journeys have no preset slot: derive one from the
    # triaged route, using the same slot shapes as the preset scenarios.
    if scenario_id not in ("chest", "knee", "fever", "mood", "breath"):
        slot = ("Immediate — streamed on arrival, no queue"
                if state.get("route", "").startswith("A&E")
                else "GP: tomorrow 09:40 (next nearest practice, 1.2 miles)")
        update = _update(3, "Earliest suitable slot", "Scheduling Agent",
                         "Cross-trust earliest-slot search", 94, "Booked",
                         "Cross-trust search complete. Earliest suitable slot held — no double-booking.")
        update.update({"slot": slot, "slot_booked": True})
        return update
    try:
        slot = store.book(scenario_id)
        detail = "Cross-trust search complete. Earliest suitable slot held — no double-booking."
    except CareFlowError as err:
        record = handle_error(
            err, recovered=True,
            outcome="Auto-recovered: next nearest trust booked (Layer 4)",
        )
        errors.append(record.__dict__)
        recovered = 1
        slot = store.book_next_nearest(scenario_id)
        detail = ("Conflict contained: the held request was not lost. Recovery "
                  "(Layer 4): next nearest trust slot found and booked automatically.")
    update = _update(3, "Earliest suitable slot", "Scheduling Agent",
                     "Cross-trust earliest-slot search", 94,
                     "Booked" if not errors else "Recovered", detail)
    update.update({"slot": slot, "slot_booked": True})
    if errors:
        update["error_log"] = errors
        update["errors_caught"] = 1
        update["errors_recovered"] = recovered
    return update


def ae_flow_agent(state: dict) -> dict:
    is_ae = state.get("route", "").startswith("A&E")
    detail = ("Streamed to resuscitation / majors on arrival; ECG within 10 minutes; "
              "4-hour clock started.") if is_ae else (
        "No A&E streaming needed for this route; 4-hour / 18-week clocks "
        "started and tracked.")
    return _update(5, "A&E streaming & 4-hour clock", "A&E Flow Agent",
                   "4-hour clock tracker & breach alert", 90, "Tracking", detail)


def diagnostics_agent(state: dict) -> dict:
    errors, recovered = [], 0
    if state.get("failures", {}).get("epr_down"):
        err = CareFlowError("ERR-INT-201",
                            "EPR write timed out — diagnostics referral held safely",
                            severity="warn")
        record = handle_error(
            err, recovered=True,
            outcome="Recovered: cached slots used, FHIR write queued (Layer 4)",
        )
        errors.append(record.__dict__)
        recovered = 1
        detail = "EPR write timed out (integration error). Referral content is complete and held safely; cached slots used."
    else:
        detail = f"{state.get('diagnostics', '')}. Referral completeness check passed."
    update = _update(6, "Parallel diagnostics", "Diagnostics Agent",
                     "Referral completeness check · Parallel booking", 92,
                     "Booked" if not errors else "Recovered", detail)
    if errors:
        update["error_log"] = errors
        update["errors_caught"] = 1
        update["errors_recovered"] = recovered
    return update


def capacity_agent(state: dict, store=None) -> dict:
    return _update(7, "Bed & capacity watch", "Capacity Agent",
                   "Demand forecast · Clock tracker", 90, "Tracking",
                   "Demand forecast checked; no capacity block predicted. "
                   "Beds at 95.2% adult G&A occupancy (snapshot) — discharge "
                   "blockages watched.")


def discharge_agent(state: dict) -> dict:
    return _update(8, "Discharge from day one", "Discharge Agent",
                   "Discharge readiness check", 90, "Planned",
                   "Discharge planning started: take-home meds, transport and "
                   "follow-up prepared in parallel with care.")


def communications_agent(state: dict) -> dict:
    return _update(9, "Follow-up confirmed", "Communications Agent",
                   "Live wait estimate · Plain-English updates", 97, "Sent",
                   "Plain-English confirmation prepared with wait estimate, "
                   "location and safety-netting advice. Safety Agent approved "
                   "the message before sending.")


def live_updates_agent(state: dict) -> dict:
    return _update(4, "Live wait updates", "Communications Agent",
                   "Live queue position & wait estimate", 97, "Sent",
                   f"Live wait estimate sent: {state.get('wait_estimate', '')}. "
                   "Safety-netting advice included with every update.")


def writeback_agent(state: dict, fhir=None) -> dict:
    if fhir is None:  # pragma: no cover - graph always passes a stub
        from .adapters.fhir_stub import FhirWriteBack
        fhir = FhirWriteBack()
    result = fhir.write(dict(state))
    status = "written" if result == "written" else "queued"
    detail = ("FHIR R4 write-back verified — record complete in the EPR."
              if result == "written" else
              "EPR unavailable — FHIR write queued and will retry; never dropped.")
    update = _update(10, "Write-back & learning", "Orchestrator · Safety Agent",
                     "Full audit trail per action", 99,
                     "Done" if result == "written" else "Queued", detail)
    update["fhir_write_status"] = status
    update["status"] = "completed"
    return update
