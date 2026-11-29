# CareFlow NHS

Phase 0 CLI for inspecting published NHS England waiting-time aggregates and the blueprint’s 330-skill implementation backlog. Python 3.10 or later. The CLI runs offline using a bundled input snapshot and has no third-party dependencies.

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

## Scope

The catalogue records IDs and names from pages 10–15. Skill execution, the LLM orchestrator, specialist agents and NHS integrations are future implementation work. This build processes public aggregates and is intended for offline operational reporting.
