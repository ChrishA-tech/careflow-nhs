"""The 3 failure-injection modes from the prototype, as automated tests."""
from careflow.graph import run_journey


def test_epr_down_uses_cached_slots_and_queues_fhir_write():
    result = run_journey("knee", failures={"epr_down": True})
    # Journey still completes — cached slots, queued write-back.
    assert result["status"] == "completed"
    assert result["slot_booked"] is True
    assert result["slot"] == "GP: tomorrow 09:40 (next nearest practice, 1.2 miles)"
    assert result["fhir_write_status"] == "queued"
    # The failed write is queued, never dropped.
    assert len(result["fhir_queued"]) == 1
    assert result["fhir_written"] == []
    codes = [e["code"] for e in result["error_log"]]
    assert "ERR-INT-201" in codes
    assert result["errors_recovered"] >= 1


def test_slot_taken_mid_booking_recovers_to_next_nearest():
    result = run_journey("knee", failures={"slot_taken": True})
    assert result["status"] == "completed"
    assert result["slot_booked"] is True
    # First choice was taken; the recovery slot is the next nearest trust.
    assert result["slot"] == "GP: tomorrow 10:25 (next nearest trust, 2.4 miles)"
    assert result["slot"] != "GP: tomorrow 09:40 (next nearest practice, 1.2 miles)"
    codes = [e["code"] for e in result["error_log"]]
    assert "ERR-SCH-409" in codes
    assert result["errors_recovered"] >= 1


def test_low_confidence_pauses_and_escalates():
    result = run_journey("knee", failures={"low_confidence": True})
    assert result["triage_confidence"] == 71
    assert result["status"] == "paused_escalated"
    assert result["escalated"] is True
    assert result["escalation_level"] == 3
    # Nothing was booked, messaged or written autonomously.
    assert result["slot_booked"] is False
    assert result["slot"] == ""
    assert result["fhir_write_status"] == "not_attempted"
    codes = [e["code"] for e in result["error_log"]]
    assert "ERR-MOD-071" in codes or "ERR-SAF-501" in codes
