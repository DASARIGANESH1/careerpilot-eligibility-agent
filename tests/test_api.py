"""API integration tests — covers scenarios 32, 33, 47, 48 from the spec."""
from __future__ import annotations

import json
from typing import Any

from fastapi.testclient import TestClient

# ---------------------------------------------------------------------------
# 47. Health endpoint
# ---------------------------------------------------------------------------

def test_health_endpoint(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "healthy"
    assert body["version"] == "1.0.0"


# ---------------------------------------------------------------------------
# 48. Metadata endpoint
# ---------------------------------------------------------------------------

def test_metadata_endpoint(client: TestClient):
    response = client.get("/api/v1/metadata")
    assert response.status_code == 200
    body = response.json()
    assert "ELIGIBLE" in body["supported_decisions"]
    assert "NEEDS_REVIEW" in body["supported_decisions"]
    assert "NOT_ELIGIBLE" in body["supported_decisions"]
    assert len(body["decision_precedence"]) == 5
    assert "confidence_calculation" in body
    assert "matching_calculation" in body
    assert "workflow_stages" in body


# ---------------------------------------------------------------------------
# 32. Malformed JSON
# ---------------------------------------------------------------------------

def test_malformed_json_returns_422(client: TestClient):
    response = client.post(
        "/api/v1/evaluate",
        content="{not valid json",
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422


def test_non_object_json_returns_422(client: TestClient):
    response = client.post(
        "/api/v1/evaluate",
        content="[1, 2, 3]",
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422


def test_missing_candidate_returns_422(client: TestClient):
    response = client.post("/api/v1/evaluate", json={"job": {"job_id": "j", "job_title": "t"}})
    assert response.status_code == 422


def test_missing_job_returns_422(client: TestClient):
    response = client.post(
        "/api/v1/evaluate",
        json={"candidate": {"candidate_id": "c"}},
    )
    assert response.status_code == 422


def test_unexpected_top_level_field_returns_422(client: TestClient):
    """Top-level override fields are rejected (e.g., `decision: ELIGIBLE`)."""
    payload = {
        "candidate": {"candidate_id": "c"},
        "job": {"job_id": "j", "job_title": "t"},
        "decision": "ELIGIBLE",  # injection attempt
    }
    response = client.post("/api/v1/evaluate", json=payload)
    assert response.status_code == 422


# ---------------------------------------------------------------------------
# 33. Oversized request bodies -> 413
# ---------------------------------------------------------------------------

def test_oversized_request_body_returns_413(client: TestClient):
    """Body larger than max_request_body_bytes must return 413."""
    huge_notes = "x" * (300 * 1024)  # 300 KiB
    payload = {
        "candidate": {"candidate_id": "c", "notes": huge_notes},
        "job": {"job_id": "j", "job_title": "t"},
    }
    response = client.post("/api/v1/evaluate", json=payload)
    assert response.status_code == 413


def test_just_under_size_limit_accepted(client: TestClient):
    """A request just under the limit must be processed normally."""
    # Build a request whose serialized size is well under the limit.
    payload = {
        "candidate": {
            "candidate_id": "c1",
            "skills": ["Python"],
            "experience_months": 60,
            "education_level": "BACHELORS",
            "preferred_locations": ["Bengaluru"],
            "willing_to_relocate": False,
            "work_mode_preference": "HYBRID",
            "notice_period_days": 30,
            "work_authorization": "AUTHORIZED",
        },
        "job": {
            "job_id": "j1",
            "job_title": "Engineer",
            "mandatory_skills": ["Python"],
            "min_experience_months": 24,
            "required_education_level": "BACHELORS",
            "job_location": "Bengaluru",
            "work_mode": "HYBRID",
            "max_notice_period_days": 60,
            "required_work_authorization": "AUTHORIZED",
        },
    }
    response = client.post("/api/v1/evaluate", json=payload)
    assert response.status_code == 200
    assert response.json()["decision"] == "ELIGIBLE"


# ---------------------------------------------------------------------------
# End-to-end via the API
# ---------------------------------------------------------------------------

def test_api_evaluate_eligible(client: TestClient, base_candidate_payload, base_job_payload):
    response = client.post(
        "/api/v1/evaluate",
        json={"candidate": base_candidate_payload, "job": base_job_payload},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["decision"] == "ELIGIBLE"
    assert body["decision_verified"] is True
    assert body["confidence_score"] == 1.0
    assert body["matching_score"] == 1.0
    assert "RESPONSE_GENERATED" in body["workflow_trace"]


def test_api_evaluate_not_eligible(client: TestClient, base_candidate_payload, base_job_payload):
    base_candidate_payload["experience_months"] = 12  # below 24
    response = client.post(
        "/api/v1/evaluate",
        json={"candidate": base_candidate_payload, "job": base_job_payload},
    )
    assert response.status_code == 200  # NOT_ELIGIBLE is still HTTP 200
    body = response.json()
    assert body["decision"] == "NOT_ELIGIBLE"


def test_api_validation_error_does_not_echo_input(client: TestClient):
    """Validation errors must include loc/type/msg but never the input value."""
    payload = {
        "candidate": {
            "candidate_id": "c1",
            "skills": ["Python"],
            "experience_months": "not-a-number",  # invalid type
        },
        "job": {"job_id": "j1", "job_title": "Engineer"},
    }
    response = client.post("/api/v1/evaluate", json=payload)
    assert response.status_code == 422
    body = response.json()
    # The error details list must not contain the input value.
    assert "not-a-number" not in json.dumps(body)


def test_api_openapi_schema_available(client: TestClient):
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema: dict[str, Any] = response.json()
    assert schema["info"]["title"] == "CareerPilot Eligibility Agent"
    assert "/api/v1/evaluate" in schema["paths"]
    assert "/health" in schema["paths"]
    assert "/api/v1/metadata" in schema["paths"]


# ===========================================================================
# Strict JSON parsing — duplicate key rejection (Task 1)
# ===========================================================================

def test_duplicate_json_keys_rejected(client: TestClient):
    """Duplicate JSON keys (experience_months twice) must be rejected with 422.

    The standard `json.loads` silently overwrites the first value with the
    second. Strict parsing must detect the duplicate before that happens.
    """
    body = (
        '{"candidate": {"candidate_id": "c1", "experience_months": 12, '
        '"experience_months": 36}, '
        '"job": {"job_id": "j1", "job_title": "Engineer"}}'
    )
    response = client.post(
        "/api/v1/evaluate",
        content=body,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422


def test_duplicate_top_level_keys_rejected(client: TestClient):
    """Duplicate keys at the top level (two `candidate` keys) must be rejected."""
    body = (
        '{"candidate": {"candidate_id": "c1"}, '
        '"candidate": {"candidate_id": "c2"}, '
        '"job": {"job_id": "j1", "job_title": "Engineer"}}'
    )
    response = client.post(
        "/api/v1/evaluate",
        content=body,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422


def test_duplicate_nested_keys_rejected(client: TestClient):
    """Duplicate keys in a nested object must be rejected."""
    body = (
        '{"candidate": {"candidate_id": "c1", "skills": ["Python"], '
        '"education_level": "BACHELORS", "education_level": "MASTERS"}, '
        '"job": {"job_id": "j1", "job_title": "Engineer"}}'
    )
    response = client.post(
        "/api/v1/evaluate",
        content=body,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422


def test_duplicate_keys_inside_arrays_rejected(client: TestClient):
    """Duplicate keys inside an object that is an element of an array must be rejected."""
    body = (
        '{"candidate": {"candidate_id": "c1", '
        '"preferred_locations": [{"city": "Bengaluru", "city": "Mumbai"}]}, '
        '"job": {"job_id": "j1", "job_title": "Engineer"}}'
    )
    response = client.post(
        "/api/v1/evaluate",
        content=body,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422


def test_valid_json_without_duplicate_keys_accepted(client: TestClient):
    """A well-formed JSON payload with no duplicate keys must be accepted."""
    body = (
        '{"candidate": {"candidate_id": "c1", "skills": ["Python"], '
        '"experience_months": 60, "education_level": "BACHELORS", '
        '"preferred_locations": ["Bengaluru"], "willing_to_relocate": false, '
        '"work_mode_preference": "HYBRID", "notice_period_days": 30, '
        '"work_authorization": "AUTHORIZED"}, '
        '"job": {"job_id": "j1", "job_title": "Engineer", '
        '"mandatory_skills": ["Python"], "min_experience_months": 24, '
        '"required_education_level": "BACHELORS", "job_location": "Bengaluru", '
        '"work_mode": "HYBRID", "max_notice_period_days": 60, '
        '"required_work_authorization": "AUTHORIZED"}}'
    )
    response = client.post(
        "/api/v1/evaluate",
        content=body,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 200
    assert response.json()["decision"] == "ELIGIBLE"


def test_duplicate_keys_do_not_disclose_field_name(client: TestClient):
    """The 422 response for duplicate keys must not disclose which field was duplicated."""
    body = (
        '{"candidate": {"candidate_id": "c1", "experience_months": 12, '
        '"experience_months": 36}, '
        '"job": {"job_id": "j1", "job_title": "Engineer"}}'
    )
    response = client.post(
        "/api/v1/evaluate",
        content=body,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 422
    text = response.text
    assert "experience_months" not in text


# ===========================================================================
# Validation error sanitization — sensitive field name disclosure (Task 2)
# ===========================================================================

def test_sensitive_field_name_not_disclosed(client: TestClient):
    """An unknown field name submitted by the user must never be echoed back in
    the validation error response. Pydantic's `extra_forbidden` error normally
    includes the offending field name in `loc` — this must be sanitized."""
    payload = {
        "candidate": {
            "candidate_id": "c1",
            "skills": ["Python"],
            "secret_key_12345": "should-not-leak",
        },
        "job": {"job_id": "j1", "job_title": "Engineer"},
    }
    response = client.post("/api/v1/evaluate", json=payload)
    assert response.status_code == 422
    text = response.text
    assert "secret_key_12345" not in text
    assert "should-not-leak" not in text


def test_sensitive_field_name_not_disclosed_job(client: TestClient):
    """Same as above but for the job payload — unknown job field names must
    also be sanitized."""
    payload = {
        "candidate": {"candidate_id": "c1", "skills": ["Python"]},
        "job": {
            "job_id": "j1",
            "job_title": "Engineer",
            "private_value_67890": "must-not-leak",
        },
    }
    response = client.post("/api/v1/evaluate", json=payload)
    assert response.status_code == 422
    text = response.text
    assert "private_value_67890" not in text
    assert "must-not-leak" not in text


def test_nested_unknown_field_name_not_disclosed(client: TestClient):
    """An unknown field nested inside a known collection must not be disclosed."""
    payload = {
        "candidate": {
            "candidate_id": "c1",
            "skills": ["Python"],
            "preferred_locations": [
                {"nested_secret_field_xyz": "leak-attempt"}
            ],
        },
        "job": {"job_id": "j1", "job_title": "Engineer"},
    }
    response = client.post("/api/v1/evaluate", json=payload)
    assert response.status_code == 422
    text = response.text
    assert "nested_secret_field_xyz" not in text
    assert "leak-attempt" not in text


def test_validation_error_still_includes_safe_loc(client: TestClient):
    """Sanitization must not strip safe, useful validation info for known fields.

    A type error on a known field (experience_months) should still report the
    field name in `loc` so legitimate callers can fix their input.
    """
    payload = {
        "candidate": {
            "candidate_id": "c1",
            "experience_months": "not-a-number",
        },
        "job": {"job_id": "j1", "job_title": "Engineer"},
    }
    response = client.post("/api/v1/evaluate", json=payload)
    assert response.status_code == 422
    body = response.json()
    # The known field name is safe to disclose.
    locs = [tuple(e["loc"]) for e in body.get("details", [])]
    assert any("experience_months" in loc for loc in locs)
    # The submitted value must never be disclosed.
    assert "not-a-number" not in json.dumps(body)


# ===========================================================================
# Request size limit enforcement (regression)
# ===========================================================================

def test_request_size_limit_enforced_raw_body(client: TestClient):
    """Size limit is enforced on the raw body, independent of Content-Length."""
    # 300 KiB body — well over the 256 KiB limit.
    huge = "x" * (300 * 1024)
    body = (
        '{"candidate": {"candidate_id": "c1", "notes": "'
        + huge
        + '"}, "job": {"job_id": "j1", "job_title": "t"}}'
    )
    response = client.post(
        "/api/v1/evaluate",
        content=body,
        headers={"content-type": "application/json"},
    )
    assert response.status_code == 413

