# CareFlow NHS

An agentic AI + LLM care-navigator concept for NHS waiting times. One patient journey is run end to end — orchestrator plus specialist agents and a 330-skill catalogue — to attack the wrong referrals, empty slots and blocked beds that sit behind the queue. Every action is checked; every error is caught, contained, recovered or escalated.

**This repository holds three complementary pieces plus the supporting documents:**

| Piece | Path | What it is |
|---|---|---|
| Interactive prototype | `careflow-prototype.html` | Self-contained HTML demo — orchestrator, 8 agents, 330-skill catalogue, 5 scenarios, failure injection, live NHS-stats section. No install. |
| Phase 0 CLI | `careflow/`, `tests/` | Dependency-free Python CLI over published NHS England aggregates, a governed skill registry, and a subprocess-isolated 10-step journey simulation. |
| LangGraph / FastAPI backend | `careflow-backend/` | The end-to-end backend: LangGraph StateGraph, 8 specialist agents, full 330-skill registry, 85% confidence gate, 5-layer error handling, `POST /journey`, 19 tests. |

Supporting documents: `careflow-nhs-blueprint.pdf` (24-page blueprint), `careflow-pilot-proposal.pdf` (9-page shadow-mode one-trust pilot), `careflow-one-page-summary.md`, and `figures-verified-2026-11-28.md`.

---

## Repository layout

```
careflow-nhs/
├── careflow-prototype.html          # interactive prototype (open in a browser)
├── careflow-nhs-blueprint.pdf       # full blueprint
├── careflow-pilot-proposal.pdf      # shadow-mode pilot proposal
├── careflow-one-page-summary.md     # one-page summary
├── figures-verified-2026-11-28.md   # NHS figures verification note
│
├── careflow/                        # Phase 0 CLI (stdlib only)
│   ├── journey.py  orchestration.py
│   └── data/ catalogue.json  waiting_times.csv
├── tests/                           # Phase 0 CLI tests (unittest)
├── .github/workflows/cli.yml        # CLI CI
│
└── careflow-backend/                # LangGraph / FastAPI backend
    ├── careflow/ … tests/
    ├── pytest.ini  requirements.txt  README.md
```

---

## 1. Interactive prototype

Open `careflow-prototype.html` in any modern browser — no server, install or login. Pick a scenario (or type symptoms), optionally inject a failure, and run a journey: the orchestrator plans it, calls specialist agents and skills in order, scores confidence at every step, and the Safety Agent checks each action before it happens. Below 85% confidence the journey pauses and escalates to a human — it never books autonomously.

## 2. Phase 0 CLI

Phase 0 CLI for inspecting published NHS England waiting-time aggregates and the blueprint’s 330-skill implementation backlog. Python 3.10 or later. Snapshot commands run offline. The CLI has no third-party Python dependencies.

```sh
python -m careflow check
python -m careflow baseline
python -m careflow catalogue --group 04
python -m unittest discover -s tests -v
```

### Data

The bundled snapshot uses the 12 November 2026 releases for September RTT and October A&E. Each row carries its period, geography, publication date, unit and source. The RTT pathway count is rounded and includes estimated missing-trust data. The RTT median excludes estimates for missing trusts. The A&E 12-hour count starts at the decision to admit. Percentage-point gaps are calculated as observed performance minus the standard.

- [September 2026 RTT statistical press notice](https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/11/Sep26-RTT-SPN-publication-PDF-391K-ojyW5x.pdf)
- [October 2026 A&E statistical commentary](https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/11/Statistical-commentary-October-2026-DW43tf.pdf)

For a later release, prepare a CSV with the header in `careflow/data/waiting_times.csv` and run `python -m careflow baseline --input path/to/snapshot.csv`. The CLI validates the input format. Verify updated values against the linked releases before distributing them.

### Governed skill execution

```sh
python -m careflow run waiting-times
python -m careflow run data-quality
python -m careflow run sandbox-pds
python -m careflow run integration-check
python -m careflow run integration-check --model gpt-4.1-mini
```

The executable registry covers waiting-time reporting (CF-11-025), snapshot data quality (CF-11-022), and NHS number verification against the fixed synthetic PDS fixture (CF-01-001). Save the JSON output to retain the timestamped run events, approved plan, skill versions, and evidence or operator-review status. Exit codes are 0 for a completed run, 2 for a blocked plan, and 3 for a failed skill in a degraded run. Independent steps retain their results when another step fails.

The default planner uses rules. With `--model`, set `OPENAI_API_KEY` in the environment and choose a model that supports structured outputs. The model receives an enumerated purpose and approved skill metadata. Local policy checks the complete plan before calling any skill. The PDS connector performs a GET against a fixed NHS sandbox fixture and returns verification metadata. [NHS England PDS sandbox example](https://developer.community.nhs.uk/t/personal-demographics-service-fhir-api-onboarding-error/6096)

The remaining blueprint skills are catalogue entries. Production PDS, e-Referral and trust EPR access require approved environments and credentials. This CLI covers aggregate reporting and synthetic integration checks.

### Ten-step journey simulation

```sh
python -m careflow journey routine
python -m careflow journey clinical-review
python -m careflow journey capacity-shortage
```

The journey orchestrator dispatches scoped tasks to Communications, Triage, Scheduling, A&E Flow, Diagnostics, Capacity, Discharge and Safety workers. Every worker invocation runs in a separate local subprocess. The Safety worker checks consent and step order before dispatch. Each completed step returns evidence for the run log. A clinical review, capacity shortage or worker failure ends the run with a named review role and exit code 3.

The simulation uses built-in synthetic cases and a deterministic plan. The staff route and discharge authorisation are fixture values. Offers, messages, diagnostic requests and write-back are simulated. The audit output records the review role for inspection and has no connection to a staffed queue. The separate `run` command retains the optional LLM planner and the real NHS aggregate and PDS sandbox integrations.

## 3. LangGraph / FastAPI backend

The full backend lives in `careflow-backend/` (see `careflow-backend/README.md`). Same orchestrator + 8 specialist agents, same 330-skill catalogue and 10-step journey, now as a LangGraph `StateGraph` with a FastAPI endpoint and tests.

```sh
cd careflow-backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m careflow run --scenario knee        # run a journey
pytest -q                                      # 19 tests
uvicorn careflow.api:app --reload              # POST /journey
```

The LLM is a pluggable interface with a deterministic rules fallback, so it runs with no API key and no network. The 85% confidence gate is enforced in code: below it, the journey pauses and escalates — it never books. Five layers of error handling (prevent → detect → contain → recover → escalate) end in a safe-stop.

---

## What is real, and what is simulated

- **Real:** the design, the 330-skill catalogue structure, the 10-step journey, a working Phase 0 CLI and a working LangGraph/FastAPI backend, and a dated snapshot of **public** NHS England statistics (RTT Sep 2026, A&E Oct 2026, plus diagnostics, cancer, ambulance and beds).
- **Simulated:** all patient journeys, slots, beds and EPR write-backs use **synthetic data only**. There is no live NHS connection and no patient-level data in this repository.
- **Not built:** live patient-level NHS integration (GP Connect / FHIR via the NHS Spine, HSCN, a data-sharing agreement, DPIA, DCB0129 / DCB0160 clinical-safety cases), production deployment, and clinical-safety certification. **This is a prototype — not a medical device, and not for real patient care.**

Real deployment is scoped in `careflow-pilot-proposal.pdf`: one pathway, one trust, shadow-mode, human-in-the-loop, governance first.

## Licence

MIT — see `LICENSE`.
