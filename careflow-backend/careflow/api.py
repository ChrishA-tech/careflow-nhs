"""FastAPI surface for CareFlow.

POST /journey accepts a scenario id (or free-text symptoms) and returns
the journey trace + decision. Synthetic patients only; no live NHS data.
"""
from __future__ import annotations

from fastapi import FastAPI
from pydantic import BaseModel, Field

from .adapters.nhs_stats import headline, load_snapshot
from .agents import _SCENARIOS
from .graph import run_journey
from .skills import group_summary, total_skills

app = FastAPI(title="CareFlow NHS — backend skeleton",
              version="0.1.0",
              description="Agentic LLM care navigator (simulated front-end + backend skeleton). "
                          "Synthetic patients only; NHS stats are a dated 29 Nov 2026 snapshot.")


class JourneyRequest(BaseModel):
    scenario: str | None = Field(default=None, description="Scenario id: chest, knee, fever, mood, breath")
    symptoms: str = ""
    age_group: str = ""
    channel: str = "NHS App"
    failures: dict = Field(default_factory=dict,
                           description="Test injections: epr_down, slot_taken, low_confidence")


class JourneyResponse(BaseModel):
    scenario_id: str
    route: str
    slot: str | None
    slot_booked: bool
    wait_estimate: str
    diagnostics: str
    triage_confidence: int
    status: str
    escalated: bool
    fhir_write_status: str
    errors_caught: int
    errors_recovered: int
    trace: list
    error_log: list
    audit_log: list


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "careflow-backend", "version": "0.1.0"}


@app.get("/scenarios")
def scenarios() -> dict:
    return {"scenarios": list(_SCENARIOS.values())}


@app.get("/skills")
def skills() -> dict:
    return {"total_skills": total_skills(), "groups": group_summary()}


@app.get("/stats")
def stats() -> dict:
    return load_snapshot()


@app.get("/stats/headline")
def stats_headline() -> dict:
    return headline()


@app.post("/journey", response_model=JourneyResponse)
def journey(req: JourneyRequest) -> JourneyResponse:
    scenario_id = req.scenario or "custom"
    result = run_journey(
        scenario_id,
        symptoms=req.symptoms,
        age_group=req.age_group,
        channel=req.channel,
        failures=req.failures,
    )
    return JourneyResponse(
        scenario_id=scenario_id,
        route=result.get("route", ""),
        slot=result.get("slot") or None,
        slot_booked=bool(result.get("slot_booked")),
        wait_estimate=result.get("wait_estimate", ""),
        diagnostics=result.get("diagnostics", ""),
        triage_confidence=int(result.get("triage_confidence", 0)),
        status=result.get("status", ""),
        escalated=bool(result.get("escalated")),
        fhir_write_status=result.get("fhir_write_status", ""),
        errors_caught=int(result.get("errors_caught", 0)),
        errors_recovered=int(result.get("errors_recovered", 0)),
        trace=result.get("trace", []),
        error_log=result.get("error_log", []),
        audit_log=result.get("audit_log", []),
    )
