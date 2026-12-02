"""LangGraph StateGraph for the 10-step CareFlow patient journey.

Flow (mirrors the prototype JOURNEY array):

    intake -> triage -> gate_after_triage --(>=85%)--> scheduling
                                        --(<85%)--> escalate -> END
    scheduling -> gate_before_comms -> live_updates -> ae_flow
    -> diagnostics -> gate_before_writeback -> capacity -> discharge
    -> follow_up -> writeback -> END

The Safety Agent is a gate node before every side-effecting step:
booking (scheduling), patient messaging (live updates / follow-up) and
the FHIR write-back. A gate veto routes to ``escalate``: the journey
pauses, no booking/message/write happens, and a clinician is alerted.
"""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from .adapters.fhir_stub import FhirWriteBack
from .adapters.slots import SlotStore
from .agents import (
    ae_flow_agent,
    capacity_agent,
    communications_agent,
    diagnostics_agent,
    discharge_agent,
    intake_agent,
    live_updates_agent,
    safety_check,
    safety_gate_agent,
    scheduling_agent,
    triage_agent,
    writeback_agent,
)
from .state import JourneyState, new_state


def _escalate(state: JourneyState) -> dict:
    return {
        "status": "paused_escalated",
        "escalated": True,
        "escalation_level": 3,
        "slot_booked": False,
        "slot": "",
        "audit_log": ["[Safety Agent] Journey paused — handed to a human clinician. "
                      "No booking, message or referral was sent autonomously."],
    }


def build_graph(*, slot_taken: bool = False, epr_down: bool = False):
    """Build the journey graph with fresh synthetic stores per run."""
    store = SlotStore(slot_taken=slot_taken)
    fhir = FhirWriteBack(epr_down=epr_down)
    graph = StateGraph(JourneyState)

    # Journey-step nodes (10 steps, in prototype order).
    graph.add_node("intake", intake_agent)
    graph.add_node("triage", triage_agent)
    graph.add_node("scheduling", lambda s: scheduling_agent(s, store=store))
    graph.add_node("live_updates", live_updates_agent)
    graph.add_node("ae_flow", ae_flow_agent)
    graph.add_node("diagnostics", diagnostics_agent)
    graph.add_node("capacity", lambda s: capacity_agent(s, store=store))
    graph.add_node("discharge", discharge_agent)
    graph.add_node("follow_up", communications_agent)
    graph.add_node("writeback", lambda s: writeback_agent(s, fhir=fhir))

    # Safety gate nodes — one before each side-effecting step.
    graph.add_node("gate_after_triage",
                   lambda s: safety_gate_agent(s, action="booking"))
    graph.add_node("gate_before_comms",
                   lambda s: safety_gate_agent(s, action="patient message"))
    graph.add_node("gate_before_writeback",
                   lambda s: safety_gate_agent(s, action="FHIR write-back"))
    graph.add_node("escalate", _escalate)

    graph.add_edge(START, "intake")
    graph.add_edge("intake", "triage")
    graph.add_edge("triage", "gate_after_triage")
    graph.add_conditional_edges(
        "gate_after_triage",
        lambda s: "proceed" if safety_check(s, "booking")[0] else "veto",
        {"proceed": "scheduling", "veto": "escalate"},
    )
    graph.add_edge("scheduling", "gate_before_comms")
    graph.add_conditional_edges(
        "gate_before_comms",
        lambda s: "proceed" if safety_check(s, "patient message")[0] else "veto",
        {"proceed": "live_updates", "veto": "escalate"},
    )
    graph.add_edge("live_updates", "ae_flow")
    graph.add_edge("ae_flow", "diagnostics")
    graph.add_edge("diagnostics", "capacity")
    graph.add_edge("capacity", "discharge")
    graph.add_edge("discharge", "follow_up")
    graph.add_edge("follow_up", "gate_before_writeback")
    graph.add_conditional_edges(
        "gate_before_writeback",
        lambda s: "proceed" if safety_check(s, "FHIR write-back")[0] else "veto",
        {"proceed": "writeback", "veto": "escalate"},
    )
    graph.add_edge("writeback", END)
    graph.add_edge("escalate", END)
    return graph.compile(), fhir


def run_journey(
    scenario_id: str,
    *,
    symptoms: str = "",
    age_group: str = "",
    channel: str = "NHS App",
    failures: dict | None = None,
) -> dict:
    """Run one journey end to end and return the final state as a dict."""
    failures = failures or {}
    # Resolve scenario defaults (symptoms/age) from the scenario, if given.
    from .agents import _SCENARIOS  # local import to avoid a cycle at module load

    scenario = _SCENARIOS.get(scenario_id, {})
    symptoms = symptoms or scenario.get("symptoms", "")
    age_group = age_group or scenario.get("age", "Adult (18–64)")
    app, fhir = build_graph(
        slot_taken=bool(failures.get("slot_taken")),
        epr_down=bool(failures.get("epr_down")),
    )
    initial = new_state(scenario_id, symptoms, age_group, channel, failures)
    final = app.invoke(initial)
    result = dict(final)
    result["fhir_queued"] = list(fhir.queued)
    result["fhir_written"] = list(fhir.written)
    return result
