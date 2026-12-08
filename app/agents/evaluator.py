"""Eligibility Evaluation Agent.

Evaluates each NormalizedRequirement against the candidate profile and
produces a RequirementEvaluation with status PASS / FAIL / UNKNOWN / CONFLICT.

Decision precedence (proposed decision; verified separately):

  Rule 1: material conflict in mandatory requirements -> NEEDS_REVIEW
  Rule 2: any definitive mandatory FAIL                -> NOT_ELIGIBLE
  Rule 3: unresolved mandatory UNKNOWN (no fails)      -> NEEDS_REVIEW
  Rule 4: all mandatory satisfied                      -> ELIGIBLE
  Rule 5: no meaningful mandatory requirements         -> NEEDS_REVIEW

When a mandatory FAIL and a mandatory UNKNOWN coexist (and no material
conflict), the decision is NOT_ELIGIBLE (documented architectural assumption).
"""
from __future__ import annotations

from app.schemas.candidate import (
    CandidateProfile,
    EducationLevel,
    WorkAuthorization,
    WorkMode,
)
from app.schemas.requirement import (
    EligibilityDecision,
    NormalizedRequirement,
    RequirementCategory,
    RequirementEvaluation,
    RequirementStatus,
)
from app.schemas.restriction import EmploymentRestriction
from app.services.conflicts import has_material_conflict_in_category
from app.services.state import WorkflowState
from app.utils.normalization import (
    education_field_satisfies,
    education_level_satisfies,
    normalize_location,
    skill_set,
    skills_satisfy,
)

STAGE_NAME = "ELIGIBILITY_EVALUATED"


# ---------------------------------------------------------------------------
# Per-category evaluators
# ---------------------------------------------------------------------------

def _eval_skill(
    req: NormalizedRequirement, candidate: CandidateProfile
) -> RequirementEvaluation:
    expected_skill = req.expected["skill"]
    available = skill_set(candidate.skills)

    if available is None:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={},
            status=RequirementStatus.UNKNOWN,
            reason_code="SKILLS_UNKNOWN",
            explanation=(
                "Candidate skill information is unknown, so the mandatory "
                f"skill '{expected_skill}' could not be verified."
            ),
        )

    matched, missing = skills_satisfy([expected_skill], available)
    if matched:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={"matched_skill": expected_skill},
            status=RequirementStatus.PASS,
            reason_code="MANDATORY_SKILL_MATCH" if req.mandatory else "OPTIONAL_SKILL_MATCH",
            explanation=(
                f"Required skill '{expected_skill}' is present in the candidate profile."
            ),
        )
    # Not matched
    if req.mandatory:
        reason = "MANDATORY_SKILL_MISSING"
        explanation = (
            f"Mandatory skill '{expected_skill}' is not present in the candidate profile."
        )
        status = RequirementStatus.FAIL
    else:
        reason = "OPTIONAL_SKILL_MISSING"
        explanation = (
            f"Optional skill '{expected_skill}' is not present in the candidate profile."
        )
        status = RequirementStatus.FAIL  # optional fails don't fail eligibility
    return RequirementEvaluation(
        requirement_id=req.requirement_id,
        category=req.category,
        mandatory=req.mandatory,
        expected=req.expected,
        observed={},
        status=status,
        reason_code=reason,
        explanation=explanation,
    )


def _eval_experience(
    req: NormalizedRequirement,
    candidate: CandidateProfile,
    conflicts: list[str],
) -> RequirementEvaluation:
    if has_material_conflict_in_category(req.category, conflicts):
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={},
            status=RequirementStatus.CONFLICT,
            reason_code="CONFLICTING_REQUIREMENTS",
            explanation=(
                "Job specifies contradictory experience bounds; this requirement "
                "cannot be reliably evaluated."
            ),
        )

    candidate_exp = candidate.experience_months
    if candidate_exp is None:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={},
            status=RequirementStatus.UNKNOWN,
            reason_code="EXPERIENCE_UNKNOWN",
            explanation="Candidate experience information is unknown.",
        )

    if "minimum_months" in req.expected:
        threshold = req.expected["minimum_months"]
        if candidate_exp >= threshold:
            return RequirementEvaluation(
                requirement_id=req.requirement_id,
                category=req.category,
                mandatory=req.mandatory,
                expected=req.expected,
                observed={"experience_months": candidate_exp},
                status=RequirementStatus.PASS,
                reason_code="EXPERIENCE_REQUIREMENT_MET",
                explanation=(
                    f"Candidate has {candidate_exp} months of experience, which "
                    f"satisfies the minimum of {threshold} months."
                ),
            )
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={"experience_months": candidate_exp},
            status=RequirementStatus.FAIL,
            reason_code="INSUFFICIENT_EXPERIENCE",
            explanation=(
                f"Candidate has {candidate_exp} months of experience, but the job "
                f"requires at least {threshold} months."
            ),
        )

    # maximum bound
    threshold = req.expected["maximum_months"]
    if candidate_exp <= threshold:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={"experience_months": candidate_exp},
            status=RequirementStatus.PASS,
            reason_code="EXPERIENCE_REQUIREMENT_MET",
            explanation=(
                f"Candidate has {candidate_exp} months of experience, which is "
                f"within the maximum of {threshold} months."
            ),
        )
    return RequirementEvaluation(
        requirement_id=req.requirement_id,
        category=req.category,
        mandatory=req.mandatory,
        expected=req.expected,
        observed={"experience_months": candidate_exp},
        status=RequirementStatus.FAIL,
        reason_code="INSUFFICIENT_EXPERIENCE",
        explanation=(
            f"Candidate has {candidate_exp} months of experience, which exceeds "
            f"the maximum of {threshold} months."
        ),
    )


def _eval_education(
    req: NormalizedRequirement, candidate: CandidateProfile
) -> RequirementEvaluation:
    if req.requirement_id == "education.level":
        required_level = EducationLevel(req.expected["level"])
        ok = education_level_satisfies(candidate.education_level, required_level)
        if ok is None:
            return RequirementEvaluation(
                requirement_id=req.requirement_id,
                category=req.category,
                mandatory=req.mandatory,
                expected=req.expected,
                observed={},
                status=RequirementStatus.UNKNOWN,
                reason_code="EDUCATION_UNKNOWN",
                explanation="Candidate education level is unknown.",
            )
        if ok:
            return RequirementEvaluation(
                requirement_id=req.requirement_id,
                category=req.category,
                mandatory=req.mandatory,
                expected=req.expected,
                observed={"education_level": candidate.education_level.value},
                status=RequirementStatus.PASS,
                reason_code="EDUCATION_REQUIREMENT_MET",
                explanation=(
                    f"Candidate education level {candidate.education_level.value} "
                    f"satisfies the required level {required_level.value}."
                ),
            )
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={"education_level": candidate.education_level.value},
            status=RequirementStatus.FAIL,
            reason_code="EDUCATION_MISMATCH",
            explanation=(
                f"Candidate education level {candidate.education_level.value} does "
                f"not satisfy the required level {required_level.value}."
            ),
        )

    # field requirement
    required_field = req.expected["field"]
    if candidate.education_field is None:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={},
            status=RequirementStatus.UNKNOWN,
            reason_code="EDUCATION_UNKNOWN",
            explanation="Candidate education field is unknown.",
        )
    ok = education_field_satisfies(candidate.education_field, required_field)
    if ok:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={"education_field": candidate.education_field},
            status=RequirementStatus.PASS,
            reason_code="EDUCATION_REQUIREMENT_MET",
            explanation=(
                f"Candidate education field '{candidate.education_field}' matches "
                f"the required field '{required_field}'."
            ),
        )
    return RequirementEvaluation(
        requirement_id=req.requirement_id,
        category=req.category,
        mandatory=req.mandatory,
        expected=req.expected,
        observed={"education_field": candidate.education_field},
        status=RequirementStatus.FAIL,
        reason_code="EDUCATION_MISMATCH",
        explanation=(
            f"Candidate education field '{candidate.education_field}' does not "
            f"match the required field '{required_field}'."
        ),
    )


def _eval_location(
    req: NormalizedRequirement, candidate: CandidateProfile
) -> RequirementEvaluation:
    job_location = req.expected["location"]
    norm_job_loc = normalize_location(job_location)

    pref = candidate.preferred_locations
    if pref is None and candidate.willing_to_relocate is None:
        # Both unknown — cannot determine location compatibility.
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={},
            status=RequirementStatus.UNKNOWN,
            reason_code="LOCATION_UNKNOWN",
            explanation=(
                "Candidate location preferences and relocation willingness are unknown."
            ),
        )

    preferred_normalized = (
        {normalize_location(p) for p in pref} if pref is not None else None
    )

    # A candidate satisfies the location requirement if the job location is in
    # their preferred list, OR they have explicitly declared willingness to
    # relocate. The two signals are evaluated separately per spec.
    in_preferred = (
        preferred_normalized is not None and norm_job_loc in preferred_normalized
    )
    willing = candidate.willing_to_relocate is True

    if in_preferred or willing:
        signal = "preferred location" if in_preferred else "relocation willingness"
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={
                "preferred_locations": pref or [],
                "willing_to_relocate": candidate.willing_to_relocate,
            },
            status=RequirementStatus.PASS,
            reason_code="LOCATION_REQUIREMENT_MET",
            explanation=(
                f"Location requirement satisfied via {signal} for job location "
                f"'{job_location}'."
            ),
        )

    # If we reach here, the candidate is known to be incompatible.
    # Determine the most accurate reason code:
    if preferred_normalized is not None and candidate.willing_to_relocate is False:
        reason = "LOCATION_MISMATCH"
        explanation = (
            f"Job location '{job_location}' is not in candidate's preferred "
            "locations and the candidate is not willing to relocate."
        )
    elif preferred_normalized is not None:
        reason = "LOCATION_MISMATCH"
        explanation = (
            f"Job location '{job_location}' is not in candidate's preferred "
            "locations and relocation willingness is unknown."
        )
    else:
        reason = "LOCATION_MISMATCH"
        explanation = (
            "Candidate is known to be unwilling to relocate and the job location "
            f"'{job_location}' is not in their preferred locations."
        )

    return RequirementEvaluation(
        requirement_id=req.requirement_id,
        category=req.category,
        mandatory=req.mandatory,
        expected=req.expected,
        observed={
            "preferred_locations": pref or [],
            "willing_to_relocate": candidate.willing_to_relocate,
        },
        status=RequirementStatus.FAIL,
        reason_code=reason,
        explanation=explanation,
    )


def _eval_work_mode(
    req: NormalizedRequirement, candidate: CandidateProfile
) -> RequirementEvaluation:
    job_mode = WorkMode(req.expected["work_mode"])
    cand_mode = candidate.work_mode_preference
    if cand_mode is None:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={},
            status=RequirementStatus.UNKNOWN,
            reason_code="WORK_MODE_UNKNOWN",
            explanation="Candidate work-mode preference is unknown.",
        )
    if cand_mode is job_mode:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={"work_mode_preference": cand_mode.value},
            status=RequirementStatus.PASS,
            reason_code="WORK_MODE_MATCH",
            explanation=(
                f"Candidate work-mode preference {cand_mode.value} matches the "
                f"job work mode {job_mode.value}."
            ),
        )
    return RequirementEvaluation(
        requirement_id=req.requirement_id,
        category=req.category,
        mandatory=req.mandatory,
        expected=req.expected,
        observed={"work_mode_preference": cand_mode.value},
        status=RequirementStatus.FAIL,
        reason_code="WORK_MODE_MISMATCH",
        explanation=(
            f"Candidate work-mode preference {cand_mode.value} does not match "
            f"the job work mode {job_mode.value}."
        ),
    )


def _eval_notice_period(
    req: NormalizedRequirement, candidate: CandidateProfile
) -> RequirementEvaluation:
    max_days = req.expected["maximum_days"]
    cand_days = candidate.notice_period_days
    if cand_days is None:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={},
            status=RequirementStatus.UNKNOWN,
            reason_code="NOTICE_PERIOD_UNKNOWN",
            explanation="Candidate notice period is unknown.",
        )
    if cand_days <= max_days:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={"notice_period_days": cand_days},
            status=RequirementStatus.PASS,
            reason_code="NOTICE_PERIOD_MET",
            explanation=(
                f"Candidate notice period of {cand_days} days is within the "
                f"permitted maximum of {max_days} days."
            ),
        )
    return RequirementEvaluation(
        requirement_id=req.requirement_id,
        category=req.category,
        mandatory=req.mandatory,
        expected=req.expected,
        observed={"notice_period_days": cand_days},
        status=RequirementStatus.FAIL,
        reason_code="NOTICE_PERIOD_EXCEEDED",
        explanation=(
            f"Candidate notice period of {cand_days} days exceeds the permitted "
            f"maximum of {max_days} days."
        ),
    )


def _eval_work_authorization(
    req: NormalizedRequirement, candidate: CandidateProfile
) -> RequirementEvaluation:
    required = WorkAuthorization(req.expected["authorization"])
    cand = candidate.work_authorization
    if cand is None:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={},
            status=RequirementStatus.UNKNOWN,
            reason_code="WORK_AUTHORIZATION_UNKNOWN",
            explanation="Candidate work authorization status is unknown.",
        )

    # The required authorization is interpreted as: the candidate must be able
    # to satisfy that authorization class. AUTHORIZED is the strongest
    # requirement (candidate must be AUTHORIZED). REQUIRES_SPONSORSHIP as a
    # requirement means the job is willing to sponsor, so any candidate status
    # satisfies it (this is a documented simplification).
    if required is WorkAuthorization.AUTHORIZED:
        ok = cand is WorkAuthorization.AUTHORIZED
    elif required is WorkAuthorization.REQUIRES_SPONSORSHIP:
        ok = cand in (WorkAuthorization.AUTHORIZED, WorkAuthorization.REQUIRES_SPONSORSHIP)
    else:  # required == NOT_AUTHORIZED
        ok = cand is WorkAuthorization.NOT_AUTHORIZED

    if ok:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={"work_authorization": cand.value},
            status=RequirementStatus.PASS,
            reason_code="WORK_AUTHORIZATION_MATCH",
            explanation=(
                f"Candidate work authorization {cand.value} satisfies the "
                f"required {required.value}."
            ),
        )
    return RequirementEvaluation(
        requirement_id=req.requirement_id,
        category=req.category,
        mandatory=req.mandatory,
        expected=req.expected,
        observed={"work_authorization": cand.value},
        status=RequirementStatus.FAIL,
        reason_code="WORK_AUTHORIZATION_MISMATCH",
        explanation=(
            f"Candidate work authorization {cand.value} does not satisfy the "
            f"required {required.value}."
        ),
    )


def _eval_restriction(
    req: NormalizedRequirement, candidate: CandidateProfile
) -> RequirementEvaluation:
    """Evaluate a mandatory employment restriction against a structured attestation.

    The candidate's ``restriction_attestations`` dict maps each
    ``EmploymentRestriction`` key to a strict boolean:

      * Key present with ``True``  → ``PASS``  (``RESTRICTION_SATISFIED``)
      * Key present with ``False`` → ``FAIL``  (``RESTRICTION_NOT_SATISFIED``)
      * Key absent                → ``UNKNOWN`` (``RESTRICTION_UNKNOWN``)

    An *unsupported* mandatory restriction (one outside the
    ``EmploymentRestriction`` enum) cannot reach here because Pydantic rejects
    it at the schema layer with a 422. The extractor only emits requirements
    for enum-valid restrictions, so ``req.expected["restriction"]`` is always
    a valid enum value string.
    """
    restriction_value = req.expected["restriction"]
    restriction_enum = EmploymentRestriction(restriction_value)

    attestations = candidate.restriction_attestations
    if restriction_enum not in attestations:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={},
            status=RequirementStatus.UNKNOWN,
            reason_code="RESTRICTION_UNKNOWN",
            explanation=(
                f"Mandatory restriction '{restriction_value}' has no corresponding "
                "candidate attestation; flagged for human review."
            ),
        )

    attested = attestations[restriction_enum]
    if attested is True:
        return RequirementEvaluation(
            requirement_id=req.requirement_id,
            category=req.category,
            mandatory=req.mandatory,
            expected=req.expected,
            observed={"attestation": True},
            status=RequirementStatus.PASS,
            reason_code="RESTRICTION_SATISFIED",
            explanation=(
                f"Candidate has attested '{restriction_value}' as satisfied."
            ),
        )
    # attested is False
    return RequirementEvaluation(
        requirement_id=req.requirement_id,
        category=req.category,
        mandatory=req.mandatory,
        expected=req.expected,
        observed={"attestation": False},
        status=RequirementStatus.FAIL,
        reason_code="RESTRICTION_NOT_SATISFIED",
        explanation=(
            f"Candidate has attested '{restriction_value}' as not satisfied."
        ),
    )


# ---------------------------------------------------------------------------
# Dispatch
# ---------------------------------------------------------------------------

def _evaluate_one(
    req: NormalizedRequirement,
    candidate: CandidateProfile,
    conflicts: list[str],
) -> RequirementEvaluation:
    if req.category is RequirementCategory.SKILL:
        return _eval_skill(req, candidate)
    if req.category is RequirementCategory.EXPERIENCE:
        return _eval_experience(req, candidate, conflicts)
    if req.category is RequirementCategory.EDUCATION:
        return _eval_education(req, candidate)
    if req.category is RequirementCategory.LOCATION:
        return _eval_location(req, candidate)
    if req.category is RequirementCategory.WORK_MODE:
        return _eval_work_mode(req, candidate)
    if req.category is RequirementCategory.NOTICE_PERIOD:
        return _eval_notice_period(req, candidate)
    if req.category is RequirementCategory.WORK_AUTHORIZATION:
        return _eval_work_authorization(req, candidate)
    if req.category is RequirementCategory.RESTRICTION:
        return _eval_restriction(req, candidate)
    # Unreachable — every category is handled above.
    raise ValueError(f"Unsupported requirement category: {req.category}")


def _propose_decision(
    evaluations: list[RequirementEvaluation],
    conflicts: list[str],
) -> EligibilityDecision:
    """Apply the documented precedence rules to propose a decision."""
    # Rule 1: material contradiction in mandatory requirements
    if conflicts:
        return EligibilityDecision.NEEDS_REVIEW

    mandatory = [e for e in evaluations if e.mandatory]

    # Rule 5: no meaningful mandatory requirements
    if not mandatory:
        return EligibilityDecision.NEEDS_REVIEW

    has_fail = any(e.status is RequirementStatus.FAIL for e in mandatory)
    has_unknown = any(e.status is RequirementStatus.UNKNOWN for e in mandatory)
    has_conflict = any(e.status is RequirementStatus.CONFLICT for e in mandatory)

    # Rule 1 (per-requirement conflict also triggers review)
    if has_conflict:
        return EligibilityDecision.NEEDS_REVIEW

    # Rule 2: definitive mandatory failure
    if has_fail:
        return EligibilityDecision.NOT_ELIGIBLE

    # Rule 3: unresolved unknown
    if has_unknown:
        return EligibilityDecision.NEEDS_REVIEW

    # Rule 4: all satisfied
    return EligibilityDecision.ELIGIBLE


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run(state: WorkflowState) -> WorkflowState:
    """Evaluate all normalized requirements and propose a decision."""
    assert state.candidate is not None and state.job is not None
    candidate = state.candidate

    evaluations = [
        _evaluate_one(req, candidate, state.conflicts)
        for req in state.normalized_requirements
    ]
    state.evaluations = evaluations
    state.proposed_decision = _propose_decision(evaluations, state.conflicts)
    state.mark_stage(STAGE_NAME)
    return state
