"""Skill registry, stats snapshot and API smoke tests."""
from fastapi.testclient import TestClient

from careflow.adapters.nhs_stats import headline
from careflow.api import app
from careflow.skills import GROUP_COUNTS, get_skill, search_skills, total_skills

client = TestClient(app)


def test_registry_holds_all_330_skills():
    assert total_skills() == 330
    assert sum(GROUP_COUNTS.values()) == 330
    assert len(GROUP_COUNTS) == 12
    assert GROUP_COUNTS["Safety, compliance & audit"] == 40
    assert GROUP_COUNTS["Intake & identity"] == 35


def test_skill_ids_are_unique_and_numbered():
    from careflow.skills import REGISTRY
    ids = [s.id for s in REGISTRY]
    assert len(set(ids)) == 330
    assert get_skill("CF-01-001").name == "NHS number validation"
    assert get_skill("CF-12-040").group == "Safety, compliance & audit"


def test_search_finds_sepsis_skill():
    assert any("sepsis" in s.name.lower() for s in search_skills("sepsis"))


def test_stats_snapshot_is_dated_not_live():
    snap = headline()
    assert snap["fetched"] == "2026-11-29"
    assert snap["rtt_pathways_waiting"] == 7400000
    assert snap["rtt_within_18_weeks_pct"] == 65.8
    assert snap["rtt_median_wait_weeks"] == 12.2
    assert snap["ae_within_4_hours_pct"] == 74.0
    assert snap["ae_waits_over_12_hours"] == 57840
    assert "NOT live" in snap["snapshot"]


def test_api_journey_knee():
    resp = client.post("/journey", json={"scenario": "knee"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["route"] == "GP appointment → MSK physiotherapy + X-ray referral"
    assert body["slot_booked"] is True
    assert body["triage_confidence"] == 93
    assert len(body["trace"]) == 10


def test_api_journey_low_confidence_escalates():
    resp = client.post("/journey", json={"scenario": "fever", "failures": {"low_confidence": True}})
    assert resp.status_code == 200
    body = resp.json()
    assert body["escalated"] is True
    assert body["slot_booked"] is False


def test_api_health_and_scenarios():
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/scenarios").json()["scenarios"]) == 5
