"""Decision verification tests — covers scenario 45 from the spec."""
from __future__ import annotations

from app.agents import evaluator, extractor, validator, verifier
from app.schemas.requirement import EligibilityDecision
from app.services.conflicts import detect_conflicts
from app.services.scoring import compute_counts, compute_scores
from app.services.state import WorkflowState
from tests.conftest import make_candidate, make_job


def _build_evaluated_state():
    """Run the workflow up to (but not including) verification."""
    c = make_candidate()
    j = make_job()
    state = WorkflowState(candidate=c, job=j, evaluation_id="test-eval")
    state = validator.run(state)
    state.conflicts = detect_conflicts(state.job)
    state = extractor.run(state)
    state = evaluator.run(state)
    state.counts = compute_counts(state.evaluations)
    state.confidence_score, state.matching_score = compute_scores(state.counts)
    return state


def test_verifier_accepts_correct_proposal():
    state = _build_evaluated_state()
    # The evaluator proposed ELIGIBLE for the matching profile.
    assert state.proposed_decision is EligibilityDecision.ELIGIBLE
    state = verifier.run(state)
    assert state.decision_verified is True
    assert state.verified_decision is EligibilityDecision.ELIGIBLE


def test_verifier_rejects_injected_eligible_on_failure():
    """Inject ELIGIBLE on a profile that should be NOT_ELIGIBLE.
    The verifier must downgrade to the correct decision."""
    c = make_candidate(experience_months=12)  # below min 24 -> FAIL
    j = make_job(min_experience_months=24)
    state = WorkflowState(candidate=c, job=j, evaluation_id="test-eval")
    state = validator.run(state)
    state.conflicts = detect_conflicts(state.job)
    state = extractor.run(state)
    state = evaluator.run(state)
    state.counts = compute_counts(state.evaluations)
    state.confidence_score, state.matching_score = compute_scores(state.counts)

    # Evaluator should already propose NOT_ELIGIBLE; inject a wrong ELIGIBLE.
    state = verifier.verify_with_injected_proposal(state, EligibilityDecision.ELIGIBLE)
    assert state.decision_verified is False  # rejected
    assert state.verified_decision is EligibilityDecision.NOT_ELIGIBLE  # safe fallback


def test_verifier_rejects_injected_not_eligible_on_full_pass():
    """Inject NOT_ELIGIBLE on a fully-passing profile; verifier must correct."""
    state = _build_evaluated_state()
    state = verifier.verify_with_injected_proposal(state, EligibilityDecision.NOT_ELIGIBLE)
    assert state.decision_verified is False
    assert state.verified_decision is EligibilityDecision.ELIGIBLE


def test_verifier_rejects_eligible_when_unknown_present():
    """ELIGIBLE cannot contain UNKNOWN mandatory requirements."""
    c = make_candidate(work_authorization=None)
    j = make_job(required_work_authorization="AUTHORIZED")
    state = WorkflowState(candidate=c, job=j, evaluation_id="test-eval")
    state = validator.run(state)
    state.conflicts = detect_conflicts(state.job)
    state = extractor.run(state)
    state = evaluator.run(state)
    state.counts = compute_counts(state.evaluations)
    state.confidence_score, state.matching_score = compute_scores(state.counts)
    state = verifier.verify_with_injected_proposal(state, EligibilityDecision.ELIGIBLE)
    assert state.decision_verified is False
    assert state.verified_decision is EligibilityDecision.NEEDS_REVIEW


def test_verifier_rejects_eligible_when_conflict_present():
    """ELIGIBLE cannot contain CONFLICT; conflict drives NEEDS_REVIEW."""
    c = make_candidate(experience_months=36)
    j = make_job(min_experience_months=36, max_experience_months=12)
    state = WorkflowState(candidate=c, job=j, evaluation_id="test-eval")
    state = validator.run(state)
    state.conflicts = detect_conflicts(state.job)
    state = extractor.run(state)
    state = evaluator.run(state)
    state.counts = compute_counts(state.evaluations)
    state.confidence_score, state.matching_score = compute_scores(state.counts)
    state = verifier.verify_with_injected_proposal(state, EligibilityDecision.ELIGIBLE)
    assert state.decision_verified is False
    assert state.verified_decision is EligibilityDecision.NEEDS_REVIEW


def test_verifier_rejects_eligible_when_no_mandatory_requirements():
    """Empty mandatory requirements can never yield ELIGIBLE."""
    c = make_candidate()
    j = make_job(
        mandatory_skills=[],
        min_experience_months=None,
        required_education_level=None,
        job_location=None,
        work_mode=None,
        max_notice_period_days=None,
        required_work_authorization=None,
    )
    state = WorkflowState(candidate=c, job=j, evaluation_id="test-eval")
    state = validator.run(state)
    state.conflicts = detect_conflicts(state.job)
    state = extractor.run(state)
    state = evaluator.run(state)
    state.counts = compute_counts(state.evaluations)
    state.confidence_score, state.matching_score = compute_scores(state.counts)
    state = verifier.verify_with_injected_proposal(state, EligibilityDecision.ELIGIBLE)
    assert state.decision_verified is False
    assert state.verified_decision is EligibilityDecision.NEEDS_REVIEW
