"""Five-layer error handling and the error taxonomy.

Layers (prototype, § Errors): prevent -> detect -> contain -> recover ->
escalate. Escalation has 4 levels, ending in safe-stop.
"""
from __future__ import annotations

from dataclasses import dataclass, field

LAYERS = ["prevent", "detect", "contain", "recover", "escalate"]

# Error taxonomy — codes used in the prototype (seeded log entries) plus
# the classes named in the blueprint (E1–E10 in the blueprint document).
# Format: ERR-<class>-<number>.
TAXONOMY = {
    "ERR-SCH-409": ("Scheduling", "Slot taken mid-booking / scheduling conflict"),
    "ERR-DAT-112": ("Data", "Referral missing attachment / incomplete referral data"),
    "ERR-MOD-071": ("Model", "Triage confidence below the 85% gate"),
    "ERR-INT-201": ("Integration", "EPR / Spine timeout or FHIR write failure"),
    "ERR-DAT-101": ("Data", "Wrong / missing NHS number or duplicate record"),
    "ERR-COM-301": ("Communication", "Patient message not delivered / wrong contact"),
    "ERR-SAF-501": ("Safety", "Action stopped by the Safety Agent (veto)"),
}


@dataclass
class CareFlowError(Exception):
    code: str
    what: str
    severity: str = "warn"  # info | warn | crit
    layer: str = "detect"
    recoverable: bool = True

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.code}: {self.what}"


@dataclass
class ErrorRecord:
    """One entry in the standard error log (same shape as the prototype)."""

    code: str
    what: str
    severity: str
    outcome: str
    layer: str = "detect"
    escalation_level: int = 0


def describe(code: str) -> str:
    """Human-readable taxonomy entry for a code, or the code itself."""
    entry = TAXONOMY.get(code)
    return f"{entry[0]} — {entry[1]}" if entry else code


def escalation_for(severity: str, recoverable: bool) -> int:
    """Escalation level: 1 auto-fix, 2 agent retry with another skill,
    3 human clinician/admin (<5 min for urgent), 4 full safe-stop."""
    if severity == "crit":
        return 3
    if not recoverable:
        return 4
    return 1


def handle_error(error: CareFlowError, *, recovered: bool, outcome: str) -> ErrorRecord:
    """Run an error through the five layers and return its log record.

    This is the single place errors are turned into log entries, so the
    layer and escalation level are always recorded consistently.
    """
    level = escalation_for(error.severity, error.recoverable) if not recovered else 1
    layer = "recover" if recovered else "escalate"
    return ErrorRecord(
        code=error.code,
        what=error.what,
        severity=error.severity,
        outcome=outcome,
        layer=layer,
        escalation_level=level,
    )
