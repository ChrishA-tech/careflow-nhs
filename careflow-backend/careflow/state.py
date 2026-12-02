"""Journey state for CareFlow.

One state object flows through the LangGraph StateGraph, mirroring the
10-step patient journey in the HTML prototype. Synthetic patients only.
"""
from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict


class TraceStep(TypedDict, total=False):
    step: int
    title: str
    agent: str
    skill: str
    confidence: int
    status: str
    detail: str


class ErrorEntry(TypedDict, total=False):
    code: str
    what: str
    severity: str  # info | warn | crit
    outcome: str
    layer: str


def _merge_dict(left: dict, right: dict) -> dict:
    return {**(left or {}), **(right or {})}


class JourneyState(TypedDict, total=False):
    # Input
    scenario_id: str
    symptoms: str
    age_group: str
    channel: str
    failures: dict  # {"epr_down": bool, "slot_taken": bool, "low_confidence": bool}
    # Triage / routing (from data/scenarios.json)
    route: str
    slot: str
    wait_estimate: str
    diagnostics: str
    triage_confidence: int
    confidence: Annotated[dict, _merge_dict]  # step name -> confidence score
    # Progress
    status: str  # running | booked | paused_escalated | completed
    escalated: bool
    escalation_level: int
    slot_booked: bool
    fhir_write_status: str  # not_attempted | written | queued | failed_queued
    # Append-only logs (LangGraph reducers so parallel/branched updates merge)
    trace: Annotated[list, operator.add]
    audit_log: Annotated[list, operator.add]
    error_log: Annotated[list, operator.add]
    errors_recovered: Annotated[int, operator.add]
    errors_caught: Annotated[int, operator.add]


CONFIDENCE_GATE = 85
"""Below this confidence on triage/booking the journey pauses and escalates
to a human clinician. It never books. (Prototype: 85% gate.)"""

JOURNEY_STEPS = [
    ("Contact & identity", "Orchestrator"),
    ("Triage & routing", "Triage Agent"),
    ("Earliest suitable slot", "Scheduling Agent"),
    ("Live wait updates", "Communications Agent"),
    ("A&E streaming & 4-hour clock", "A&E Flow Agent"),
    ("Parallel diagnostics", "Diagnostics Agent"),
    ("Bed & capacity watch", "Capacity Agent"),
    ("Discharge from day one", "Discharge Agent"),
    ("Follow-up confirmed", "Communications Agent"),
    ("Write-back & learning", "Orchestrator · Safety Agent"),
]


def new_state(
    scenario_id: str,
    symptoms: str,
    age_group: str,
    channel: str = "NHS App",
    failures: dict | None = None,
) -> JourneyState:
    """Fresh journey state. ``failures`` are test-injection flags only."""
    return JourneyState(
        scenario_id=scenario_id,
        symptoms=symptoms,
        age_group=age_group,
        channel=channel,
        failures=failures or {},
        route="",
        slot="",
        wait_estimate="",
        diagnostics="",
        triage_confidence=0,
        confidence={},
        status="running",
        escalated=False,
        escalation_level=0,
        slot_booked=False,
        fhir_write_status="not_attempted",
        trace=[],
        audit_log=[],
        error_log=[],
        errors_recovered=0,
        errors_caught=0,
    )


def trace_step(
    step: int,
    title: str,
    agent: str,
    skill: str,
    confidence: int,
    status: str,
    detail: str = "",
) -> TraceStep:
    return TraceStep(
        step=step,
        title=title,
        agent=agent,
        skill=skill,
        confidence=confidence,
        status=status,
        detail=detail,
    )
