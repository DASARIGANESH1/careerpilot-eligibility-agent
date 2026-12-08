"""Eligibility engine tests — covers scenarios 1–29 from the spec.

Uses pytest parameterization where it improves readability.
"""
from __future__ import annotations

import pytest

from app.schemas.requirement import EligibilityDecision, RequirementStatus
from app.services.workflow import evaluate
from tests.conftest import make_candidate, make_job

# ---------------------------------------------------------------------------
# 1. All mandatory requirements satisfied -> ELIGIBLE
# ---------------------------------------------------------------------------

def test_all_mandatory_satisfied_is_eligible():
    c = make_candidate()
    j = make_job()
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.ELIGIBLE
    assert r.decision_verified is True
    assert r.confidence_score == 1.0
    assert r.matching_score == 1.0


# ---------------------------------------------------------------------------
# 2–4. Experience boundary tests (parameterized)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("candidate_months", "expected_decision"),
    [
        (24, EligibilityDecision.ELIGIBLE),        # exactly equals minimum
        (60, EligibilityDecision.ELIGIBLE),        # exceeds minimum
        (12, EligibilityDecision.NOT_ELIGIBLE),    # below minimum
        (0, EligibilityDecision.NOT_ELIGIBLE),     # zero experience
    ],
    ids=["exact_min", "exceeds_min", "below_min", "zero_exp"],
)
def test_experience_boundaries(candidate_months, expected_decision):
    c = make_candidate(experience_months=candidate_months)
    j = make_job(min_experience_months=24)
    r = evaluate(c, j)
    assert r.decision is expected_decision


def test_experience_exactly_at_minimum_passes():
    """Boundary: candidate at exactly 24 months vs min 24 must PASS (>=)."""
    c = make_candidate(experience_months=24)
    j = make_job(min_experience_months=24)
    r = evaluate(c, j)
    exp_eval = next(e for e in r.requirement_evaluations if e.requirement_id == "experience.minimum")
    assert exp_eval.status is RequirementStatus.PASS


# ---------------------------------------------------------------------------
# 6. High skill match but insufficient experience
# ---------------------------------------------------------------------------

def test_high_skill_match_insufficient_experience_is_not_eligible():
    c = make_candidate(skills=["Python", "React", "PostgreSQL", "Docker"], experience_months=12)
    j = make_job(
        mandatory_skills=["Python", "React", "PostgreSQL"],
        min_experience_months=24,
    )
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE
    # High confidence (everything resolved), low matching (one mandatory fail).
    assert r.confidence_score == 1.0
    assert r.matching_score < 1.0


# ---------------------------------------------------------------------------
# 7–9. Skill edge cases
# ---------------------------------------------------------------------------

def test_missing_mandatory_skill_fails():
    c = make_candidate(skills=["Python"])
    j = make_job(mandatory_skills=["Python", "Java"])
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE
    java_eval = next(
        e for e in r.requirement_evaluations
        if e.expected.get("skill") == "Java"
    )
    assert java_eval.status is RequirementStatus.FAIL


def test_unknown_skills_produces_unknown_and_needs_review():
    c = make_candidate(skills=None)
    j = make_job(mandatory_skills=["Python"])
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NEEDS_REVIEW
    skill_eval = next(e for e in r.requirement_evaluations if e.requirement_id.startswith("skill.mandatory"))
    assert skill_eval.status is RequirementStatus.UNKNOWN


def test_explicitly_empty_skill_list():
    """Empty list = known to have no skills -> mandatory skills FAIL."""
    c = make_candidate(skills=[])
    j = make_job(mandatory_skills=["Python"])
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


# ---------------------------------------------------------------------------
# 10–13. Skill normalization (parameterized)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("candidate_skills", "job_skills", "should_pass"),
    [
        (["python"], ["Python"], True),                  # case-insensitive
        (["  python  "], ["Python"], True),              # whitespace
        (["Python", "python"], ["Python"], True),        # dedup
        (["JavaScript"], ["Java"], False),               # NOT aliased
        (["Java"], ["JavaScript"], False),               # NOT aliased (reverse)
        (["C"], ["C++"], False),                         # NOT aliased
        (["React.js"], ["React"], True),                 # documented alias
        (["Postgres"], ["PostgreSQL"], True),            # documented alias
        (["NodeJS"], ["Node.js"], True),                 # documented alias
    ],
    ids=["case_insensitive", "whitespace", "dedup", "java_vs_js", "js_vs_java",
         "c_vs_cpp", "react_alias", "postgres_alias", "node_alias"],
)
def test_skill_normalization(candidate_skills, job_skills, should_pass):
    c = make_candidate(skills=candidate_skills, experience_months=60)
    # Strip all other mandatory requirements to isolate skill behavior.
    j = make_job(
        mandatory_skills=job_skills,
        min_experience_months=None,
        required_education_level=None,
        job_location=None,
        work_mode=None,
        max_notice_period_days=None,
        required_work_authorization=None,
    )
    r = evaluate(c, j)
    if should_pass:
        assert r.decision is EligibilityDecision.ELIGIBLE
    else:
        assert r.decision is EligibilityDecision.NOT_ELIGIBLE


def test_unicode_normalization():
    """NFKC normalization: fullwidth 'Ｐｙｔｈｏｎ' should match 'Python'."""
    c = make_candidate(skills=["Ｐｙｔｈｏｎ"], experience_months=60)
    j = make_job(
        mandatory_skills=["Python"],
        min_experience_months=None,
        required_education_level=None,
        job_location=None,
        work_mode=None,
        max_notice_period_days=None,
        required_work_authorization=None,
    )
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.ELIGIBLE


# ---------------------------------------------------------------------------
# 16–18. Education
# ---------------------------------------------------------------------------

def test_education_requirement_satisfied():
    c = make_candidate(education_level="MASTERS")
    j = make_job(required_education_level="BACHELORS")
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.ELIGIBLE


def test_education_requirement_not_satisfied():
    c = make_candidate(education_level="HIGH_SCHOOL")
    j = make_job(required_education_level="BACHELORS")
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


def test_unknown_education_produces_unknown():
    c = make_candidate(education_level=None)
    j = make_job(required_education_level="BACHELORS")
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NEEDS_REVIEW


def test_education_specialization_mismatch():
    """A MASTERS in a different field does NOT satisfy a field requirement."""
    c = make_candidate(education_level="MASTERS", education_field="Mechanical Engineering")
    j = make_job(
        required_education_level="BACHELORS",
        required_education_field="Computer Science",
    )
    r = evaluate(c, j)
    # Field FAIL drives NOT_ELIGIBLE even though level would PASS.
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


# ---------------------------------------------------------------------------
# 20–22. Location
# ---------------------------------------------------------------------------

def test_location_requirement_satisfied_via_preferred():
    c = make_candidate(preferred_locations=["Bengaluru"], willing_to_relocate=False)
    j = make_job(job_location="Bengaluru")
    r = evaluate(c, j)
    loc_eval = next(e for e in r.requirement_evaluations if e.category.value == "location")
    assert loc_eval.status is RequirementStatus.PASS


def test_location_requirement_satisfied_via_relocation():
    c = make_candidate(preferred_locations=["Mumbai"], willing_to_relocate=True)
    j = make_job(job_location="Bengaluru")
    r = evaluate(c, j)
    loc_eval = next(e for e in r.requirement_evaluations if e.category.value == "location")
    assert loc_eval.status is RequirementStatus.PASS


def test_location_requirement_not_satisfied():
    c = make_candidate(preferred_locations=["Mumbai"], willing_to_relocate=False)
    j = make_job(job_location="Bengaluru")
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


def test_unknown_relocation_willingness():
    """preferred_locations present, willing_to_relocate=None, location absent."""
    c = make_candidate(preferred_locations=["Mumbai"], willing_to_relocate=None)
    j = make_job(job_location="Bengaluru")
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE
    # The location is known-not-preferred; relocation willingness being unknown
    # does not flip this to UNKNOWN because preferred set is definitive.


def test_fully_unknown_location_signals_unknown():
    c = make_candidate(preferred_locations=None, willing_to_relocate=None)
    j = make_job(job_location="Bengaluru")
    r = evaluate(c, j)
    loc_eval = next(e for e in r.requirement_evaluations if e.category.value == "location")
    assert loc_eval.status is RequirementStatus.UNKNOWN
    assert r.decision is EligibilityDecision.NEEDS_REVIEW


# ---------------------------------------------------------------------------
# 23. Work mode
# ---------------------------------------------------------------------------

def test_work_mode_mismatch():
    c = make_candidate(work_mode_preference="REMOTE")
    j = make_job(work_mode="ON_SITE")
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


def test_work_mode_unknown():
    c = make_candidate(work_mode_preference=None)
    j = make_job(work_mode="HYBRID")
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NEEDS_REVIEW


# ---------------------------------------------------------------------------
# 24–25. Work authorization
# ---------------------------------------------------------------------------

def test_missing_work_authorization_unknown():
    c = make_candidate(work_authorization=None)
    j = make_job(required_work_authorization="AUTHORIZED")
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NEEDS_REVIEW


def test_work_authorization_mismatch():
    c = make_candidate(work_authorization="NOT_AUTHORIZED")
    j = make_job(required_work_authorization="AUTHORIZED")
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


# ---------------------------------------------------------------------------
# 26–27. Notice period
# ---------------------------------------------------------------------------

def test_notice_period_exactly_at_limit():
    c = make_candidate(notice_period_days=60)
    j = make_job(max_notice_period_days=60)
    r = evaluate(c, j)
    np_eval = next(e for e in r.requirement_evaluations if e.category.value == "notice_period")
    assert np_eval.status is RequirementStatus.PASS


def test_notice_period_exceeds_limit():
    c = make_candidate(notice_period_days=90)
    j = make_job(max_notice_period_days=60)
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


# ---------------------------------------------------------------------------
# 28. Contradictory min/max experience
# ---------------------------------------------------------------------------

def test_contradictory_experience_bounds_yields_needs_review():
    c = make_candidate(experience_months=36)
    j = make_job(min_experience_months=36, max_experience_months=12)
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NEEDS_REVIEW
    assert len(r.detected_conflicts) >= 1
    # Experience requirements should be flagged CONFLICT.
    exp_evals = [e for e in r.requirement_evaluations if e.category.value == "experience"]
    assert all(e.status is RequirementStatus.CONFLICT for e in exp_evals)


# ---------------------------------------------------------------------------
# 29. Unsupported mandatory employment restriction
# ---------------------------------------------------------------------------

def test_unsupported_mandatory_restriction_yields_needs_review():
    """The schema enum rejects unknown restrictions; an enum member that the
    candidate cannot attest to (which is all of them, since the candidate
    schema does not model per-restriction attestations) yields UNKNOWN, which
    drives NEEDS_REVIEW.
    """
    c = make_candidate()
    j = make_job(mandatory_restrictions=["DRIVERS_LICENSE"])
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NEEDS_REVIEW
    restriction_evals = [e for e in r.requirement_evaluations if e.category.value == "restriction"]
    assert len(restriction_evals) == 1
    assert restriction_evals[0].status is RequirementStatus.UNKNOWN


# ---------------------------------------------------------------------------
# 43. Mandatory failure combined with unknown information -> NOT_ELIGIBLE
# ---------------------------------------------------------------------------

def test_mandatory_failure_with_unknown_yields_not_eligible():
    """Per documented precedence: FAIL + UNKNOWN (no conflict) -> NOT_ELIGIBLE."""
    c = make_candidate(
        experience_months=12,           # FAIL: below 24
        work_authorization=None,        # UNKNOWN
    )
    j = make_job(min_experience_months=24, required_work_authorization="AUTHORIZED")
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


# ---------------------------------------------------------------------------
# 44. Optional skills cannot override mandatory failure
# ---------------------------------------------------------------------------

def test_optional_skills_cannot_override_mandatory_failure():
    c = make_candidate(skills=["Python"], experience_months=12)
    j = make_job(
        mandatory_skills=["Python"],
        optional_skills=["React", "Docker", "Kubernetes", "Go"],
        min_experience_months=24,
    )
    r = evaluate(c, j)
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE
    # Optional skills matched count may be > 0 but does not affect decision.
    assert r.requirement_counts.optional_satisfied >= 0


# ---------------------------------------------------------------------------
# 49. Deterministic decisions for equivalent inputs
# ---------------------------------------------------------------------------

def test_deterministic_for_equivalent_inputs():
    c1 = make_candidate()
    c2 = make_candidate()
    j1 = make_job()
    j2 = make_job()
    r1 = evaluate(c1, j1)
    r2 = evaluate(c2, j2)
    assert r1.decision is r2.decision
    assert r1.confidence_score == r2.confidence_score
    assert r1.matching_score == r2.matching_score
    assert r1.requirement_counts == r2.requirement_counts
