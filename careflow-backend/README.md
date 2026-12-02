# CareFlow NHS — Python / LangGraph backend skeleton (v0.1.0)

The end-to-end backend for **CareFlow NHS**, the agentic LLM care
navigator for UK NHS wait times. It completes the project alongside the
existing interactive HTML prototype: same orchestrator + 8 specialist
agents, same 330-skill catalogue, same 10-step patient journey, same
5 scenarios and the same 85% confidence gate — now as runnable Python
code with a LangGraph StateGraph, a FastAPI endpoint and tests.

## What is real vs simulated

| Thing | Status |
|---|---|
| Blueprint, 330-skill catalogue structure, 10-step journey, 5 scenarios | Ported from the prototype / blueprint — real design |
| NHS headline figures (RTT, A&E, diagnostics, cancer, ambulance, beds) | **Dated snapshot fetched 29 Nov 2026** — see `data/nhs_stats_2026-11-29.json`. Not live polling; the backend never calls NHS England at run time |
| Patient journeys, slots, beds, EPR writes | **Simulated.** Synthetic patients only, in-memory slot store, FHIR R4 write-back *stub* |
| LLM | **Pluggable interface with a deterministic rules fallback** (`RulesLLM` in `careflow/agents.py`). Runs with no API key and no network calls to an LLM vendor. A UK-hosted model can be wired in later |

## Quick start

```bash
cd careflow-backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Run a journey (CLI)

```bash
python -m careflow run --scenario knee
python -m careflow run --scenario chest
python -m careflow run --scenario knee --fail slot_taken
python -m careflow run --scenario knee --fail epr_down
python -m careflow run --scenario knee --fail low_confidence
python -m careflow run --scenario knee --json
python -m careflow scenarios
python -m careflow stats
```

Free-text symptoms use the rules fallback instead of a preset scenario:

```bash
python -m careflow run --scenario custom --symptoms "Crushing chest pain for 20 minutes"
```

## Run the tests

```bash
pytest -q
```

All tests pass with no API key and no network access to an LLM vendor.

## Start the API

```bash
uvicorn careflow.api:app --reload
# then: curl -X POST localhost:8000/journey -H 'Content-Type: application/json' \
#        -d '{"scenario": "knee"}'
```

Endpoints: `GET /health`, `GET /scenarios`, `GET /skills`,
`GET /stats`, `GET /stats/headline`, `POST /journey`
(`{scenario | symptoms, age_group, channel, failures}` →
trace + decision).

## Layout

```
careflow/
  state.py        JourneyState, 85% gate, 10 journey steps
  skills.py       Skill registry — all 330 slots in 12 groups
  agents.py       8 specialist agents + pluggable LLM interface
  graph.py        LangGraph StateGraph; Safety Agent gate nodes
  errors.py       5-layer handling + error taxonomy
  adapters/
    slots.py      Synthetic in-memory slot/bed store
    nhs_stats.py  Loads the 29 Nov 2026 snapshot as data
    fhir_stub.py  FHIR R4 write-back stub (queues, retries once, never drops)
  api.py          FastAPI: POST /journey
tests/            5 scenarios · 3 failure modes · safety gate · registry/API
data/
  nhs_stats_2026-11-29.json   Dated snapshot (England only)
  scenarios.json              5 scenarios, copied from the HTML prototype
```

## The 85% confidence gate (enforced in code)

Below 85% confidence on triage/booking the journey **pauses and
escalates to a human clinician — it never books**. The Safety Agent is
a gate node in the graph before every side-effecting step (booking,
patient message, FHIR write-back). See `tests/test_safety_gate.py`.

## Error handling

Five layers — prevent → detect → contain → recover → escalate — with
4 escalation levels ending in safe-stop, and the taxonomy from the
prototype (`ERR-SCH-409` slot taken, `ERR-DAT-112` incomplete referral,
`ERR-MOD-071` low triage confidence, `ERR-INT-201` EPR timeout,
`ERR-SAF-501` Safety veto). See `careflow/errors.py`.

## What is still NOT built

- **Live patient-level NHS integration** — no GP Connect / FHIR live
  connection, no NHS Spine, no HSCN, no real patient records. That
  needs a partner trust, data-sharing agreement, DPIA and
  DCB0129/DCB0160 safety cases, starting in NHS test environments.
- **Production deployment** — no hosting, auth, monitoring or scaling.
- **Clinical safety certification** — no DCB0129/DCB0160 safety case,
  no MHRA assessment, no clinical sign-off. This skeleton must not be
  used for real patient care.
- A real LLM wiring (the interface is ready; the default is rules).
