# CareFlow NHS — Whole Project Package

Prepared 29 November 2026. Backend and pilot proposal added 2 December 2026.

## What is in this zip

- `careflow-prototype.html` — the working prototype in one self-contained HTML file (orchestrator, 8 agents, 330-skill catalogue, 5 patient scenarios, failure-injection switches, Live NHS stats section).
- `careflow-backend/` — the end-to-end Python / LangGraph backend (19 files). LangGraph StateGraph through the 10-step journey, 8 specialist agents, full 330-skill registry, 85% confidence gate, 5-layer error handling, FastAPI `POST /journey`, and 19 tests. See `careflow-backend/README.md` for how to run it.
- `careflow-nhs-blueprint.pdf` — the full 24-page blueprint (A4 PDF).
- `careflow-pilot-proposal.pdf` — the 9-page safety-first shadow-mode one-trust pilot proposal (one knee/MSK pathway, human-in-the-loop, governance first).
- `careflow-one-page-summary.md` — a one-page shareable summary of the blueprint.
- `figures-verified-2026-11-28.md` — verification note for the headline NHS waiting-time figures, with sources and caveats.

## How to run it

Prototype: unzip, open `careflow-prototype.html` in any modern browser — no server, install or login needed.

Backend:
```
cd careflow-backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m careflow run --scenario knee
pytest -q
uvicorn careflow.api:app --reload
```

## What is real, and what is simulated

- Headline NHS figures are a dated snapshot fetched 29 November 2026 from the latest NHS England releases (RTT September 2026, A&E October 2026, plus diagnostics, cancer, ambulance and bed occupancy). They do not poll live. Refresh due 10 December 2026, when the next releases land.
- Patient journeys, slots, beds and EPR writes are simulated with synthetic patients only. The backend uses a deterministic rules fallback for the LLM, so it runs with no API key. There is no live NHS connection and no patient-level data in this package.
- Live patient-level data would need a partner NHS trust, GP Connect / FHIR integration via the NHS Spine, HSCN access, a data-sharing agreement, DPIA and clinical-safety approval (DCB0129 / DCB0160). Production deployment and clinical safety certification are not built.

## Next steps, if you want them

1. Add a citations page to the blueprint.
2. Wire in a UK-hosted LLM behind the pluggable interface in `careflow/agents.py`.
3. Refresh the NHS stats snapshot when the 10 December 2026 releases land.
