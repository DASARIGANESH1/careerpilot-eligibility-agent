"""Scoring tests — covers scenarios 40–42 from the spec."""
from __future__ import annotations

import pytest

from app.schemas.requirement import EligibilityDecision, RequirementStatus
from app.services.scoring import compute_counts, compute_scores
from app.services.workflow import evaluate
from tests.conftest import make_candidate, make_job

# ---------------------------------------------------------------------------
# 40. Confidence score calculation
# ---------------------------------------------------------------------------

def test_confidence_score_calculation():
    """5 mandatory: 4 PASS, 1 FAIL, 0 UNKNOWN.
    confidence = (4+1)/5 = 1.0
    matching  = 4/5 = 0.8
    decision  = NOT_ELIGIBLE
    """
    c = make_candidate(skills=["Python"], experience_months=12)  # exp FAIL
    j = make_job(
        mandatory_skills=["Python"],
        min_experience_months=24,
        required_education_level="BACHELORS",
        job_location="Bengaluru",
        work_mode="HYBRID",
        max_notice_period_days=60,
        required_work_authorization="AUTHORIZED",
    )
    r = evaluate(c, j)
    # 7 mandatory requirements in this job, 6 PASS, 1 FAIL (experience)
    total = r.requirement_counts.total_mandatory
    passed = r.requirement_counts.passed
    failed = r.requirement_counts.failed
    unknown = r.requirement_counts.unknown
    assert unknown == 0
    assert failed == 1
    assert passed == total - 1
    assert r.confidence_score == 1.0  # everything resolved
    assert r.matching_score == pytest.approx(passed / total, abs=1e-4)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


def test_confidence_reflects_unknown_requirements():
    """When some mandatory info is UNKNOWN, confidence < 1.0."""
    c = make_candidate(work_authorization=None)  # UNKNOWN
    j = make_job(required_work_authorization="AUTHORIZED")
    r = evaluate(c, j)
    assert r.requirement_counts.unknown >= 1
    assert r.confidence_score < 1.0


# ---------------------------------------------------------------------------
# 41. Confidence score boundaries
# ---------------------------------------------------------------------------

def test_confidence_boundaries():
    """Confidence and matching both in [0.0, 1.0] across scenarios."""
    scenarios = [
        (make_candidate(), make_job()),  # all PASS
        (make_candidate(experience_months=12), make_job(min_experience_months=24)),  # FAIL
        (make_candidate(work_authorization=None), make_job(required_work_authorization="AUTHORIZED")),  # UNKNOWN
    ]
    for c, j in scenarios:
        r = evaluate(c, j)
        assert 0.0 <= r.confidence_score <= 1.0
        assert 0.0 <= r.matching_score <= 1.0


def test_high_confidence_still_ineligible():
    """Demonstrates that high confidence does not mean high eligibility."""
    c = make_candidate(experience_months=12)
    j = make_job(min_experience_months=24)
    r = evaluate(c, j)
    assert r.confidence_score == 1.0
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


# ---------------------------------------------------------------------------
# 42. Zero applicable mandatory requirements -> 0.0 / 0.0 / NEEDS_REVIEW
# ---------------------------------------------------------------------------

def test_zero_mandatory_requirements():
    c = make_candidate()
    j = make_job(
        mandatory_skills=[],
        min_experience_months=None,
        required_education_level=None,
        job_location=None,
        work_mode=None,
        max_notice_period_days=None,
        required_work_authorization=None,
        mandatory_restrictions=[],
    )
    r = evaluate(c, j)
    assert r.requirement_counts.total_mandatory == 0
    assert r.confidence_score == 0.0
    assert r.matching_score == 0.0
    assert r.decision is EligibilityDecision.NEEDS_REVIEW


# ---------------------------------------------------------------------------
# Direct unit-level checks of the scoring primitives
# ---------------------------------------------------------------------------

def test_compute_counts_unit():
    from app.schemas.requirement import RequirementCategory, RequirementEvaluation
    evs = [
        RequirementEvaluation(
            requirement_id="a", category=RequirementCategory.SKILL, mandatory=True,
            expected={}, observed={}, status=RequirementStatus.PASS,
            reason_code="MANDATORY_SKILL_MATCH", explanation="",
        ),
        RequirementEvaluation(
            requirement_id="b", category=RequirementCategory.SKILL, mandatory=True,
            expected={}, observed={}, status=RequirementStatus.FAIL,
            reason_code="MANDATORY_SKILL_MISSING", explanation="",
        ),
        RequirementEvaluation(
            requirement_id="c", category=RequirementCategory.SKILL, mandatory=True,
            expected={}, observed={}, status=RequirementStatus.UNKNOWN,
            reason_code="SKILLS_UNKNOWN", explanation="",
        ),
        RequirementEvaluation(
            requirement_id="d", category=RequirementCategory.SKILL, mandatory=True,
            expected={}, observed={}, status=RequirementStatus.CONFLICT,
            reason_code="CONFLICTING_REQUIREMENTS", explanation="",
        ),
        RequirementEvaluation(
            requirement_id="e", category=RequirementCategory.SKILL, mandatory=False,
            expected={}, observed={}, status=RequirementStatus.PASS,
            reason_code="OPTIONAL_SKILL_MATCH", explanation="",
        ),
    ]
    counts = compute_counts(evs)
    assert counts == {
        "total_mandatory": 4, "passed": 1, "failed": 1,
        "unknown": 1, "conflicting": 1, "optional_satisfied": 1,
    }


def test_compute_scores_zero_denominator():
    counts = {"total_mandatory": 0, "passed": 0, "failed": 0,
              "unknown": 0, "conflicting": 0, "optional_satisfied": 0}
    assert compute_scores(counts) == (0.0, 0.0)


def test_compute_scores_full_resolution():
    counts = {"total_mandatory": 4, "passed": 3, "failed": 1,
              "unknown": 0, "conflicting": 0, "optional_satisfied": 0}
    confidence, matching = compute_scores(counts)
    assert confidence == 1.0
    assert matching == 0.75
