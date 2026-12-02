"""Synthetic in-memory slot / bed store, seeded like the HTML prototype.

No real slots, beds or patients. The store is seeded from
data/scenarios.json (first-choice slot per scenario) plus a next-nearest
fallback slot used when the first choice is taken mid-booking.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..errors import CareFlowError

_DATA = Path(__file__).resolve().parents[2] / "data" / "scenarios.json"

# Next-nearest fallback per scenario, used by the slot-taken recovery path.
NEXT_NEAREST = {
    "chest": "Immediate — streamed on arrival at next nearest A&E (resus)",
    "knee": "GP: tomorrow 10:25 (next nearest trust, 2.4 miles)",
    "fever": "UTC: today 16:40 (next nearest UTC, 1.9 miles)",
    "mood": "GP: Friday 09:15 (own practice, next available)",
    "breath": "GP: today 17:30 (own practice, extended hours)",
}


class SlotStore:
    """In-memory synthetic slots. One instance per journey run."""

    def __init__(self, *, slot_taken: bool = False) -> None:
        self._taken: set[str] = set()
        self._slot_taken_injected = slot_taken
        with open(_DATA, encoding="utf-8") as fh:
            self._scenarios = {s["id"]: s for s in json.load(fh)["scenarios"]}

    def first_choice(self, scenario_id: str) -> str:
        return self._scenarios[scenario_id]["slot"]

    def next_nearest(self, scenario_id: str) -> str:
        return NEXT_NEAREST[scenario_id]

    def book_slot(self, slot: str) -> str:
        """Book an explicit (free-text / custom) slot."""
        if slot in self._taken:
            raise CareFlowError(
                "ERR-SCH-409", f"Slot taken mid-booking — {slot}", severity="warn")
        self._taken.add(slot)
        return slot

    def book(self, scenario_id: str) -> str:
        """Book the first-choice slot.

        Raises ERR-SCH-409 (slot taken mid-booking) once when the failure
        is injected, or if the slot was already booked in this store.
        """
        slot = self.first_choice(scenario_id)
        if self._slot_taken_injected or slot in self._taken:
            self._slot_taken_injected = False
            raise CareFlowError(
                "ERR-SCH-409",
                f"Slot taken mid-booking — {slot}",
                severity="warn",
            )
        self._taken.add(slot)
        return slot

    def book_next_nearest(self, scenario_id: str) -> str:
        slot = self.next_nearest(scenario_id)
        self._taken.add(slot)
        return slot

    def bed_snapshot(self) -> dict:
        """Synthetic bed/capacity picture, consistent with the stats snapshot."""
        return {
            "adult_general_acute_occupancy_pct": 95.2,
            "safe_flow_reference_pct": 85,
            "medically_fit_for_discharge_per_day": 13600,
            "capacity_block_predicted": False,
        }
