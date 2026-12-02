"""Skill registry — the full 330-skill catalogue in 12 groups.

Representative skills are ported verbatim from the HTML prototype
(SKILL_GROUPS). The registry holds all 330 slots: each group has exactly
its blueprint count, and slots beyond the representative skills are
labelled catalogue slots whose detail lives in the blueprint
(CF-<group>-<n>). They are not invented clinical skills — the registry
is a placeholder holder for the full catalogue, and ``is_representative``
tells the two apart.
"""
from __future__ import annotations

from dataclasses import dataclass, field

# (group name, blueprint count, owner agent id, representative skills)
_GROUPS = [
    ("Intake & identity", 35, "safety", [
        "NHS number validation", "GP registration check", "Identity verification",
        "Consent capture & withdrawal", "Duplicate record detection & merge",
        "Language & interpreter need", "Accessibility need capture",
        "Next-of-kin & carer flag", "Safeguarding flag", "Vulnerability & frailty flag",
        "Summary Care Record fetch", "Digital exclusion check & phone fallback",
        "Document / photo upload validation", "Missing-data chase",
    ]),
    ("Triage & clinical navigation", 30, "triage", [
        "Structured symptom intake", "Red-flag scan (chest pain, sepsis, stroke)",
        "NEWS2 scoring", "Mental health crisis routing", "Paediatric routing",
        "Pregnancy routing", "Falls & frailty risk score",
        "Self-care & pharmacy-first routing", "NHS Pathways rules fallback",
        "Confidence scoring & escalation gate",
    ]),
    ("GP & primary care", 30, "scheduling", [
        "Same-day slot finder", "e-Consult triage & routing",
        "Repeat appointment booking", "Long-term condition review recall",
        "Vaccination recall", "Blood pressure / health check booking",
        "Cross-practice slot search", "DNA-risk reminder & rebooking",
    ]),
    ("A&E & emergency", 30, "aeflow", [
        "Arrival streaming (minors / majors)", "4-hour clock tracker & breach alert",
        "Sepsis alert pathway", "Chest pain pathway",
        "Minor injuries redirect to UTC / pharmacy", "Cubicle allocation",
        "Ambulance handover time tracker", "12-hour bed-wait escalation",
    ]),
    ("Beds, wards & discharge", 25, "capacity", [
        "Live bed finder", "Discharge readiness check",
        "Pharmacy-to-take-home tracking", "Patient transport booking",
        "Community bed finder", "Delayed discharge alert",
        "Discharge planning from admission", "Home care package trigger",
    ]),
    ("Diagnostics & referrals", 25, "diagnostics", [
        "Test ordering support", "6-week diagnostic clock tracker",
        "MRI / CT / ultrasound slot matcher", "Referral completeness check",
        "2-week cancer pathway tracker", "Results chasing & routing",
        "Parallel test booking",
        "Missing-attachment detection (e.g. referral photos)",
    ]),
    ("Pharmacy & prescriptions", 20, "discharge", [
        "Prescription check", "Allergy & interaction check",
        "Repeat prescription routing", "Discharge meds reconciliation",
        "Pharmacy-first condition routing", "Controlled-drug flag",
    ]),
    ("Staffing & capacity", 25, "capacity", [
        "Rota gap finder", "Locum matcher", "Theatre list optimiser",
        "Clinic overbooking guard", "Winter surge planner",
        "Sickness-absence impact forecast",
    ]),
    ("Ambulance & transport", 20, "aeflow", [
        "Category 1–4 prioritisation support", "Handover delay alert",
        "Non-emergency transport booking", "Inter-hospital transfer coordination",
        "Transport eligibility check",
    ]),
    ("Communication & access", 25, "comms", [
        "Live queue position & wait estimate", "SMS / app / phone updates",
        "Interpreter booking", "Easy-read letters",
        "Appointment reminders & rebooking",
        "Results notification in plain English",
        "Carer & next-of-kin updates (with consent)",
    ]),
    ("Forecasting, data & optimisation", 25, "capacity", [
        "Demand forecast by hour / day", "No-show (DNA) prediction",
        "Waiting-list validation", "Bottleneck finder",
        "Slot utilisation optimiser", "Cross-trust earliest-slot search",
    ]),
    ("Safety, compliance & audit", 40, "safety", [
        "Pre-action clinical safety check", "Consent audit",
        "GDPR / DPIA compliance check", "Bias check on routing decisions",
        "Clinician override logger", "Full audit trail per action",
        "Near-miss logger", "Safe-stop & on-call alert",
    ]),
]

GROUP_COUNTS = {name: count for name, count, _, _ in _GROUPS}
assert sum(GROUP_COUNTS.values()) == 330, sum(GROUP_COUNTS.values())


@dataclass(frozen=True)
class Skill:
    """One skill slot. Contract: inputs -> outputs, with a confidence field."""

    id: str  # e.g. CF-01-001
    name: str
    group: str
    owner_agent: str
    inputs: tuple = ("patient request",)
    outputs: tuple = ("result", "confidence")
    is_representative: bool = True


def _build_registry() -> list[Skill]:
    skills: list[Skill] = []
    for gi, (name, count, owner, representative) in enumerate(_GROUPS, start=1):
        for n in range(1, count + 1):
            skill_id = f"CF-{gi:02d}-{n:03d}"
            if n <= len(representative):
                skills.append(Skill(skill_id, representative[n - 1], name, owner))
            else:
                # Catalogue slot: detail in the blueprint, not an invented skill.
                skills.append(Skill(
                    skill_id,
                    f"{name} — catalogue skill {n} (see blueprint {skill_id})",
                    name, owner, is_representative=False,
                ))
    return skills


REGISTRY: list[Skill] = _build_registry()
_BY_ID = {s.id: s for s in REGISTRY}


def total_skills() -> int:
    return len(REGISTRY)


def skills_by_group(group: str) -> list[Skill]:
    return [s for s in REGISTRY if s.group == group]


def skills_by_agent(agent_id: str) -> list[Skill]:
    return [s for s in REGISTRY if s.owner_agent == agent_id]


def get_skill(skill_id: str) -> Skill | None:
    return _BY_ID.get(skill_id)


def search_skills(query: str) -> list[Skill]:
    q = query.strip().lower()
    if not q:
        return []
    return [s for s in REGISTRY if q in s.name.lower() or q in s.group.lower()]


def group_summary() -> list[dict]:
    return [
        {
            "group": name,
            "count": count,
            "owner_agent": owner,
            "representative_shown": len(rep),
        }
        for name, count, owner, rep in _GROUPS
    ]
