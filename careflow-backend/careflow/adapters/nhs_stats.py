"""NHS England stats snapshot loader.

Loads data/nhs_stats_2026-11-29.json — a dated snapshot fetched
29 November 2026. This is data, not live polling: nothing here calls
NHS England, and the snapshot label travels with every figure returned.
"""
from __future__ import annotations

import json
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "data" / "nhs_stats_2026-11-29.json"


def load_snapshot() -> dict:
    with open(_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def headline() -> dict:
    """The headline figures the prototype shows, with their snapshot label."""
    snap = load_snapshot()
    return {
        "snapshot": snap["label"],
        "fetched": snap["fetched"],
        "coverage": snap["coverage"],
        "rtt_pathways_waiting": snap["rtt"]["pathways_waiting"],
        "rtt_within_18_weeks_pct": snap["rtt"]["within_18_weeks_pct"],
        "rtt_median_wait_weeks": snap["rtt"]["median_wait_weeks"],
        "ae_within_4_hours_pct": snap["ae"]["within_4_hours_pct"],
        "ae_waits_over_12_hours": snap["ae"]["waits_over_12_hours_decision_to_admit"],
    }
