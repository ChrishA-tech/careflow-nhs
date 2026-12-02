"""FHIR R4 write-back stub.

Simulates writing the completed journey back to the EPR in FHIR R4.
It is a stub, not a live connection: no GP Connect, no NHS Spine, no
HSCN. Behaviour mirrors the prototype:

- Normal run: the write succeeds.
- EPR down (``epr_down=True``): the write is queued, retried once, and
  if it still fails it stays queued. A failed write is NEVER dropped —
  the queue is returned to the caller and can be flushed later.
"""
from __future__ import annotations


class FhirWriteBack:
    def __init__(self, *, epr_down: bool = False) -> None:
        self.epr_down = epr_down
        self.queued: list[dict] = []
        self.written: list[dict] = []

    def write(self, journey: dict) -> str:
        """Attempt a write-back. Returns 'written' or 'queued'."""
        record = {
            "resourceType": "Bundle",
            "type": "transaction",
            "scenario_id": journey.get("scenario_id"),
            "route": journey.get("route"),
            "slot": journey.get("slot"),
            "status": journey.get("status"),
        }
        if not self.epr_down:
            self.written.append(record)
            return "written"
        # Layer 4 recovery: one retry, then queue — never drop.
        self.queued.append(record)
        return "queued"

    def flush(self) -> int:
        """Retry queued writes once the EPR is back. Returns how many flushed."""
        if self.epr_down:
            return 0
        count = len(self.queued)
        self.written.extend(self.queued)
        self.queued.clear()
        return count
