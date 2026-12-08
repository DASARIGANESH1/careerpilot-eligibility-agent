"""Response Generation Agent.

Converts the verified WorkflowState into the final EvaluationResponse. This
agent *must not* run before the verifier has marked the decision verified
(or has explicitly substituted a safe fallback).
"""
from __future__ import annotations

from app.core.errors import WorkflowIntegrityError
from app.schemas.requirement import RequirementStatus
from app.schemas.response import EvaluationResponse, RequirementCounts
from app.services.state import WorkflowState

STAGE_NAME = "RESPONSE_GENERATED"


def _build_supporting_reasons(state: WorkflowState) -> list[str]:
    reasons: list[str] = []
    for ev in state.evaluations:
        if ev.mandatory and ev.status is RequirementStatus.PASS:
            reasons.append(ev.explanation)
    return reasons


def _build_missing_qualifications(state: WorkflowState) -> list[str]:
    missing: list[str] = []
    for ev in state.evaluations:
        if ev.mandatory and ev.status is RequirementStatus.FAIL:
            missing.append(ev.explanation)
    return missing


def _build_unresolved(state: WorkflowState) -> list[str]:
    unresolved: list[str] = []
    for ev in state.evaluations:
        if ev.mandatory and ev.status in (RequirementStatus.UNKNOWN, RequirementStatus.CONFLICT):
            unresolved.append(ev.explanation)
    return unresolved


def run(state: WorkflowState) -> EvaluationResponse:
    """Materialize the final API response object."""
    # Workflow invariant: response cannot be generated before verification.
    if "DECISION_VERIFIED" not in state.completed_stages:
        raise WorkflowIntegrityError(
            "Response generation attempted before decision verification."
        )
    if state.verified_decision is None:
        raise WorkflowIntegrityError("Verified decision is missing.")
    if state.candidate is None or state.job is None:
        raise WorkflowIntegrityError("Inputs are missing at response time.")

    state.mark_stage(STAGE_NAME)

    counts = state.counts
    return EvaluationResponse(
        evaluation_id=state.evaluation_id,
        candidate_id=state.candidate.candidate_id,
        job_id=state.job.job_id,
        decision=state.verified_decision,
        confidence_score=state.confidence_score,
        matching_score=state.matching_score,
        supporting_reasons=_build_supporting_reasons(state),
        missing_qualifications=_build_missing_qualifications(state),
        unresolved_information=_build_unresolved(state),
        detected_conflicts=list(state.conflicts),
        security_warnings=list(state.security_warnings),
        requirement_counts=RequirementCounts(**counts),
        requirement_evaluations=list(state.evaluations),
        decision_verified=state.decision_verified,
        workflow_trace=list(state.completed_stages),
    )
