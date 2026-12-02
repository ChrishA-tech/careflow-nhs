"""All 5 prototype scenarios, end to end through the LangGraph graph."""
from careflow.graph import run_journey

EXPECTED = {
    "chest": {"route": "A&E — resuscitation / majors, ECG within 10 minutes",
              "slot": "Immediate — streamed on arrival, no queue", "conf": 96},
    "knee": {"route": "GP appointment → MSK physiotherapy + X-ray referral",
             "slot": "GP: tomorrow 09:40 (next nearest practice, 1.2 miles)", "conf": 93},
    "fever": {"route": "Same-day GP / Urgent Treatment Centre",
              "slot": "UTC: today 15:20, 0.8 miles away", "conf": 91},
    "mood": {"route": "GP appointment + NHS Talking Therapies self-referral",
             "slot": "GP: Thursday 11:10 (own practice)", "conf": 89},
    "breath": {"route": "Same-day GP assessment, escalate to A&E if SpO₂ low",
               "slot": "GP: today 16:05 (own practice)", "conf": 88},
}


def test_all_five_scenarios():
    for scenario_id, expected in EXPECTED.items():
        result = run_journey(scenario_id)
        assert result["route"] == expected["route"], scenario_id
        assert result["slot"] == expected["slot"], scenario_id
        assert result["triage_confidence"] == expected["conf"], scenario_id
        assert result["slot_booked"] is True, scenario_id
        assert result["status"] == "completed", scenario_id
        assert result["fhir_write_status"] == "written", scenario_id
        assert result["escalated"] is False, scenario_id
        # The 10 journey steps all ran, in order.
        assert [s["step"] for s in result["trace"]] == list(range(1, 11)), scenario_id


def test_chest_pain_is_ae_streamed():
    result = run_journey("chest")
    ae_step = [s for s in result["trace"] if s["step"] == 5][0]
    assert "resuscitation" in ae_step["detail"].lower() or "Streamed" in ae_step["detail"]
    assert result["wait_estimate"].startswith("0 min")


def test_free_text_symptoms_use_rules_fallback():
    result = run_journey("custom", symptoms="Crushing chest pain for 20 minutes")
    assert result["triage_confidence"] == 96
    assert result["route"].startswith("A&E")
    assert result["status"] == "completed"
