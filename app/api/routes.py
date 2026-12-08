"""REST API routes for the CareerPilot Eligibility Agent."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.core.config import settings
from app.core.errors import (
    CareerPilotError,
    MalformedPayloadError,
    RequestTooLargeError,
    WorkflowIntegrityError,
)
from app.core.security import parse_json_strict, sanitize_validation_errors
from app.schemas.candidate import CandidateProfile
from app.schemas.job import JobDescription
from app.schemas.response import ErrorBody, HealthResponse
from app.services.workflow import evaluate

router = APIRouter()

#: Known field names for each schema, used to sanitize validation error locs.
#: Computed once at import time from the Pydantic model field definitions so
#: they stay in sync with the schemas automatically.
_CANDIDATE_FIELDS: set[str] = set(CandidateProfile.model_fields.keys())
_JOB_FIELDS: set[str] = set(JobDescription.model_fields.keys())


# ---------------------------------------------------------------------------
# /health
# ---------------------------------------------------------------------------

@router.get("/health", response_model=HealthResponse, tags=["meta"])
def health() -> HealthResponse:
    return HealthResponse(status="healthy", version=settings.version)


# ---------------------------------------------------------------------------
# /api/v1/metadata
# ---------------------------------------------------------------------------

@router.get("/api/v1/metadata", tags=["meta"])
def metadata() -> dict[str, Any]:
    return {
        "application": settings.app_name,
        "version": settings.version,
        "supported_decisions": ["ELIGIBLE", "NOT_ELIGIBLE", "NEEDS_REVIEW"],
        "supported_requirement_categories": [
            "skill",
            "experience",
            "education",
            "location",
            "work_mode",
            "notice_period",
            "work_authorization",
            "restriction",
        ],
        "supported_requirement_statuses": ["PASS", "FAIL", "UNKNOWN", "CONFLICT"],
        "decision_precedence": [
            "Rule 1: Material contradiction in mandatory requirements -> NEEDS_REVIEW",
            "Rule 2: Definitive mandatory failure -> NOT_ELIGIBLE",
            "Rule 3: Unresolved mandatory unknown (no failures) -> NEEDS_REVIEW",
            "Rule 4: All mandatory satisfied -> ELIGIBLE",
            "Rule 5: No meaningful mandatory requirements -> NEEDS_REVIEW",
        ],
        "confidence_calculation": (
            "Resolved Applicable Mandatory Requirements / Total Applicable Mandatory Requirements"
        ),
        "matching_calculation": (
            "Passed Applicable Mandatory Requirements / Total Applicable Mandatory Requirements"
        ),
        "workflow_stages": [
            "INPUT_VALIDATED",
            "REQUIREMENTS_EXTRACTED",
            "ELIGIBILITY_EVALUATED",
            "DECISION_VERIFIED",
            "RESPONSE_GENERATED",
        ],
        "request_size_limit_bytes": settings.max_request_body_bytes,
    }


# ---------------------------------------------------------------------------
# /api/v1/evaluate
# ---------------------------------------------------------------------------

class EvaluateRequest(dict):
    """Loose container so we can do our own size+parse validation."""

    pass


@router.post("/api/v1/evaluate", tags=["evaluate"])
async def evaluate_endpoint(request: Request) -> JSONResponse:
    """Evaluate a candidate profile against a job description.

    The request body must be a JSON object with two top-level keys:
    `candidate` and `job`. Both must conform to their respective schemas.
    """
    # ----- 1. Independent request-size enforcement (not relying on Content-Length) -----
    body: bytes = await request.body()
    if len(body) > settings.max_request_body_bytes:
        err = RequestTooLargeError()
        return JSONResponse(
            status_code=err.http_status,
            content=err.to_dict(),
        )

    # ----- 2. Parse JSON safely with strict duplicate-key rejection -----
    try:
        payload: Any = parse_json_strict(body)
    except (ValueError, TypeError):
        # Covers malformed JSON AND duplicate JSON keys. A single generic
        # message is used for both — no field names or values are disclosed.
        err = MalformedPayloadError(
            public_message="Request body is not valid JSON.",
            http_status=422,
        )
        return JSONResponse(status_code=err.http_status, content=err.to_dict())

    if not isinstance(payload, dict):
        err = MalformedPayloadError(
            public_message="Request body must be a JSON object.",
            http_status=422,
        )
        return JSONResponse(status_code=err.http_status, content=err.to_dict())

    # ----- 3. Reject unexpected top-level override fields -----
    allowed_top_level = {"candidate", "job"}
    unexpected = set(payload.keys()) - allowed_top_level
    if unexpected:
        # Specifically reject eligibility-override attempts at the top level.
        err = MalformedPayloadError(
            public_message="Unexpected top-level fields are not permitted.",
            http_status=422,
        )
        return JSONResponse(status_code=err.http_status, content=err.to_dict())

    candidate_payload = payload.get("candidate")
    job_payload = payload.get("job")
    if candidate_payload is None or job_payload is None:
        err = MalformedPayloadError(
            public_message="Request must include both 'candidate' and 'job' objects.",
            http_status=422,
        )
        return JSONResponse(status_code=err.http_status, content=err.to_dict())

    # ----- 4. Pydantic schema validation (candidate and job separately) -----
    # Validating separately lets us sanitize each error list against the
    # correct schema's known field names, preventing cross-schema leakage
    # of unknown field names.
    try:
        candidate = CandidateProfile.model_validate(candidate_payload)
    except ValidationError as exc:
        safe_errors = sanitize_validation_errors(exc.errors(), _CANDIDATE_FIELDS)
        return JSONResponse(
            status_code=422,
            content={
                "error": "ValidationError",
                "message": "Input schema validation failed.",
                "details": safe_errors,
            },
        )

    try:
        job = JobDescription.model_validate(job_payload)
    except ValidationError as exc:
        safe_errors = sanitize_validation_errors(exc.errors(), _JOB_FIELDS)
        return JSONResponse(
            status_code=422,
            content={
                "error": "ValidationError",
                "message": "Input schema validation failed.",
                "details": safe_errors,
            },
        )

    # ----- 5. Run the workflow -----
    try:
        response = evaluate(candidate, job)
    except WorkflowIntegrityError:
        # Internal integrity failure — return a sanitized 500.
        return JSONResponse(
            status_code=500,
            content=ErrorBody(
                error="WorkflowIntegrityError",
                message="Internal workflow integrity check failed.",
            ).model_dump(),
        )
    except CareerPilotError as exc:
        return JSONResponse(status_code=exc.http_status, content=exc.to_dict())

    # Business decisions (including NOT_ELIGIBLE) are HTTP 200.
    return JSONResponse(status_code=200, content=response.model_dump())
