"""The 85% confidence gate: below 85% the journey never books."""
from careflow.agents import safety_check
from careflow.graph import run_journey
from careflow.state import CONFIDENCE_GATE, new_state


def test_gate_is_85():
    assert CONFIDENCE_GATE == 85


def test_safety_check_vetoes_below_gate():
    state = new_state("knee", "knee pain", "Older adult (65+)")
    state["triage_confidence"] = 84
    approved, reason = safety_check(state, "booking")
    assert approved is False
    assert "85%" in reason


def test_safety_check_approves_at_gate():
    state = new_state("knee", "knee pain", "Older adult (65+)")
    state["triage_confidence"] = 85
    approved, _ = safety_check(state, "booking")
    assert approved is True


def test_low_confidence_never_books():
    result = run_journey("knee", failures={"low_confidence": True})
    assert result["triage_confidence"] < 85
    assert result["slot_booked"] is False
    assert result["slot"] == ""
    # Only the intake + triage trace steps ran before the gate stopped it.
    assert [s["step"] for s in result["trace"]] == [1, 2]


def test_safety_veto_is_logged():
    result = run_journey("mood", failures={"low_confidence": True})
    assert any(e["code"] == "ERR-SAF-501" for e in result["error_log"])
    assert any("Safety Agent" in line and "VETOED" in line
               for line in result["audit_log"])


def test_unclassifiable_free_text_escalates_not_books():
    result = run_journey("custom", symptoms="I feel a bit odd and tired, not sure")
    assert result["triage_confidence"] == 70
    assert result["status"] == "paused_escalated"
    assert result["slot_booked"] is False
