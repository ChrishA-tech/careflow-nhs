# CareFlow NHS

Phase 0 CLI for inspecting published NHS England waiting-time aggregates and the blueprint’s 330-skill implementation backlog. Python 3.10 or later. Snapshot commands run offline. The CLI has no third-party Python dependencies.

```sh
python -m careflow check
python -m careflow baseline
python -m careflow catalogue --group 04
python -m unittest discover -s tests -v
```

## Data

The bundled snapshot uses the 12 November 2026 releases for September RTT and October A&E. Each row carries its period, geography, publication date, unit and source. The RTT pathway count is rounded and includes estimated missing-trust data. The RTT median excludes estimates for missing trusts. The A&E 12-hour count starts at the decision to admit. Percentage-point gaps are calculated as observed performance minus the standard.

- [September 2026 RTT statistical press notice](https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/11/Sep26-RTT-SPN-publication-PDF-391K-ojyW5x.pdf)
- [October 2026 A&E statistical commentary](https://www.england.nhs.uk/statistics/wp-content/uploads/sites/2/2026/11/Statistical-commentary-October-2026-DW43tf.pdf)

For a later release, prepare a CSV with the header in `careflow/data/waiting_times.csv` and run `python -m careflow baseline --input path/to/snapshot.csv`. The CLI validates the input format. Verify updated values against the linked releases before distributing them.

## Governed skill execution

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

## Ten-step journey simulation

```sh
python -m careflow journey routine
python -m careflow journey clinical-review
python -m careflow journey capacity-shortage
```

The journey orchestrator dispatches scoped tasks to Communications, Triage, Scheduling, A&E Flow, Diagnostics, Capacity, Discharge and Safety workers. Every worker invocation runs in a separate local subprocess. The Safety worker checks consent and step order before dispatch. Each completed step returns evidence for the run log. A clinical review, capacity shortage or worker failure ends the run with a named review role and exit code 3.

The simulation uses built-in synthetic cases and a deterministic plan. The staff route and discharge authorisation are fixture values. Offers, messages, diagnostic requests and write-back are simulated. The audit output records the review role for inspection and has no connection to a staffed queue. The separate `run` command retains the optional LLM planner and the real NHS aggregate and PDS sandbox integrations.
