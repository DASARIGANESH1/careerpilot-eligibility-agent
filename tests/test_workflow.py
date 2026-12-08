"""Workflow tests — covers scenario 46 from the spec."""
from __future__ import annotations

import pytest

from app.agents import responder
from app.core.errors import WorkflowIntegrityError
from app.schemas.requirement import EligibilityDecision
from app.services.state import WorkflowState
from app.services.workflow import evaluate
from tests.conftest import make_candidate, make_job


def test_workflow_trace_contains_all_stages_in_order():
    c = make_candidate()
    j = make_job()
    r = evaluate(c, j)
    expected = [
        "INPUT_VALIDATED",
        "REQUIREMENTS_EXTRACTED",
        "ELIGIBILITY_EVALUATED",
        "DECISION_VERIFIED",
        "RESPONSE_GENERATED",
    ]
    assert r.workflow_trace == expected


def test_response_cannot_be_generated_before_verification():
    """Construct a state where DECISION_VERIFIED was never marked; responder
    must raise WorkflowIntegrityError."""
    c = make_candidate()
    j = make_job()
    state = WorkflowState(candidate=c, job=j, evaluation_id="test-eval")
    # Stages INPUT_VALIDATED, REQUIREMENTS_EXTRACTED, ELIGIBILITY_EVALUATED
    # marked but NOT DECISION_VERIFIED.
    state.completed_stages = [
        "INPUT_VALIDATED",
        "REQUIREMENTS_EXTRACTED",
        "ELIGIBILITY_EVALUATED",
    ]
    state.verified_decision = EligibilityDecision.ELIGIBLE  # not actually verified
    with pytest.raises(WorkflowIntegrityError):
        responder.run(state)


def test_workflow_state_is_request_scoped():
    """Two separate evaluate() calls must produce two independent states."""
    c1 = make_candidate()
    c2 = make_candidate(experience_months=12)
    j = make_job(min_experience_months=24)
    r1 = evaluate(c1, j)
    r2 = evaluate(c2, j)
    assert r1.decision is EligibilityDecision.ELIGIBLE
    assert r2.decision is EligibilityDecision.NOT_ELIGIBLE
    assert r1.evaluation_id != r2.evaluation_id


def test_evaluation_id_can_be_supplied():
    c = make_candidate()
    j = make_job()
    r = evaluate(c, j, evaluation_id="synthetic-evaluation-001")
    assert r.evaluation_id == "synthetic-evaluation-001"
