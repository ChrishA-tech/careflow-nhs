"""Execute reviewed, read-only skills with a constrained planning interface."""

import csv
import json
import os
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

PDS_ID = "9000000009"
PDS_URL = f"https://sandbox.api.service.nhs.uk/personal-demographics/FHIR/R4/Patient/{PDS_ID}"
OPENAI_URL = "https://api.openai.com/v1/chat/completions"
PURPOSES = {
    "waiting-times": ("CF-11-025",),
    "data-quality": ("CF-11-022",),
    "sandbox-pds": ("CF-01-001",),
    "integration-check": ("CF-11-022", "CF-01-001"),
}


class IntegrationError(Exception):
    pass


class RejectRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def request_json(request):
    opener = build_opener(RejectRedirects())
    attempts = 2 if request.get_method() == "GET" else 1
    for attempt in range(attempts):
        try:
            with opener.open(request, timeout=20) as response:
                payload = response.read(1_000_001)
            if len(payload) > 1_000_000:
                raise IntegrationError("upstream response exceeded size limit")
            return json.loads(payload)
        except HTTPError as exc:
            if attempt + 1 == attempts or exc.code not in {429, 500, 502, 503, 504}:
                raise IntegrationError(f"upstream returned HTTP {exc.code}") from exc
        except (TimeoutError, URLError) as exc:
            if attempt + 1 == attempts:
                raise IntegrationError("upstream connection failed") from exc
        except (UnicodeError, ValueError) as exc:
            raise IntegrationError("upstream returned invalid JSON") from exc


def check_pds():
    request_id = str(uuid4())
    request = Request(PDS_URL, headers={
        "Accept": "application/fhir+json",
        "X-Request-ID": request_id,
        "X-Correlation-ID": str(uuid4()),
        "NHSD-End-User-Organisation-ODS": "Y12345",
        "NHSD-Session-URID": "555254240100",
    })
    resource = request_json(request)
    if not isinstance(resource, dict) or (
        resource.get("resourceType"), resource.get("id")
    ) != ("Patient", PDS_ID):
        raise IntegrationError("unexpected PDS sandbox Patient resource")
    return {"environment": "sandbox", "resource_type": "Patient",
            "request_id": request_id, "source": PDS_URL, "fixture_verified": True}


def llm_plan(purpose, skills, model):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise IntegrationError("OPENAI_API_KEY is required for the LLM planner")
    tasks = [{"id": skill, "name": skills[skill]} for skill in PURPOSES[purpose]]
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": "Order the approved independent skills for this "
             "operational purpose. Include each skill exactly once."},
            {"role": "user", "content": json.dumps({"purpose": purpose, "skills": tasks})},
        ],
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "careflow_plan", "strict": True,
            "schema": {"type": "object", "additionalProperties": False,
                       "required": ["steps"], "properties": {"steps": {
                           "type": "array", "items": {
                               "type": "string", "enum": list(PURPOSES[purpose]),
                           },
                       }}},
        }},
    }
    request = Request(OPENAI_URL, data=json.dumps(payload).encode(), headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json",
    }, method="POST")
    response = request_json(request)
    try:
        choice = response["choices"][0]
        if choice["finish_reason"] != "stop" or choice["message"].get("refusal"):
            raise ValueError("model did not return a completed plan")
        return json.loads(choice["message"]["content"])["steps"]
    except (IndexError, KeyError, TypeError, ValueError) as exc:
        raise IntegrationError("model did not return a completed plan") from exc


def run(purpose, names, load_baseline, model=None):
    def report():
        return load_baseline()

    def validate_data():
        rows = load_baseline()
        return {
            "metrics": len(rows),
            "releases": sorted({row["published"] for row in rows}),
            "sources": sorted({row["source"] for row in rows}),
        }

    handlers = {
        "CF-11-025": ("capacity", report),
        "CF-11-022": ("capacity", validate_data),
        "CF-01-001": ("intake", check_pds),
    }
    required = PURPOSES[purpose]
    if any(skill not in handlers or skill not in names for skill in required):
        raise RuntimeError("approved skill is missing from the executable catalogue")
    result = {
        "run_id": str(uuid4()), "purpose": purpose,
        "planner": model or "rules", "events": [],
    }

    def record(agent, status, **details):
        result["events"].append({"at": datetime.now(timezone.utc).isoformat(),
                                 "agent": agent, "status": status, **details})

    try:
        plan = llm_plan(purpose, names, model) if model else list(required)
        if (not isinstance(plan, list) or any(not isinstance(step, str) for step in plan)
                or sorted(plan) != sorted(required)):
            raise IntegrationError("plan does not match approved scope")
        record("safety", "approved", steps=plan)
    except IntegrationError as exc:
        record("safety", "blocked", error_class="E7", error=str(exc), next_action="operator_review")
        result["status"] = "blocked"
        return result

    result["status"] = "completed"
    for skill in plan:
        agent, execute = handlers[skill]
        try:
            record(agent, "completed", skill=skill, version="1.0", evidence=execute())
        except (IntegrationError, ValueError, OSError, csv.Error) as exc:
            result["status"] = "degraded"
            # Input errors may contain CSV content. Record a fixed message.
            error = str(exc) if isinstance(exc, IntegrationError) else "invalid or unavailable snapshot"
            record(agent, "failed", skill=skill, version="1.0",
                   error_class="E5" if isinstance(exc, IntegrationError) else "E1",
                   error=error, next_action="operator_review")
    return result
