"""Requirement Extraction Agent.

Converts a structured JobDescription into a flat list of individually
evaluable NormalizedRequirement objects. Each requirement gets a stable ID
and a comparison operator. Free-text job description is *never* used to
derive requirements — only structured fields.
"""
from __future__ import annotations

from app.schemas.job import JobDescription
from app.schemas.requirement import NormalizedRequirement, RequirementCategory
from app.services.state import WorkflowState

STAGE_NAME = "REQUIREMENTS_EXTRACTED"


def _skill_requirements(job: JobDescription) -> list[NormalizedRequirement]:
    reqs: list[NormalizedRequirement] = []
    for idx, skill in enumerate(job.mandatory_skills):
        reqs.append(
            NormalizedRequirement(
                requirement_id=f"skill.mandatory.{idx}",
                category=RequirementCategory.SKILL,
                mandatory=True,
                expected={"skill": skill},
                comparison="in",
            )
        )
    for idx, skill in enumerate(job.optional_skills):
        reqs.append(
            NormalizedRequirement(
                requirement_id=f"skill.optional.{idx}",
                category=RequirementCategory.SKILL,
                mandatory=False,
                expected={"skill": skill},
                comparison="in",
            )
        )
    return reqs


def _experience_requirements(job: JobDescription) -> list[NormalizedRequirement]:
    reqs: list[NormalizedRequirement] = []
    if job.min_experience_months is not None:
        reqs.append(
            NormalizedRequirement(
                requirement_id="experience.minimum",
                category=RequirementCategory.EXPERIENCE,
                mandatory=True,
                expected={"minimum_months": job.min_experience_months},
                comparison="ge",
            )
        )
    if job.max_experience_months is not None:
        reqs.append(
            NormalizedRequirement(
                requirement_id="experience.maximum",
                category=RequirementCategory.EXPERIENCE,
                mandatory=True,
                expected={"maximum_months": job.max_experience_months},
                comparison="le",
            )
        )
    return reqs


def _education_requirements(job: JobDescription) -> list[NormalizedRequirement]:
    reqs: list[NormalizedRequirement] = []
    if job.required_education_level is not None:
        reqs.append(
            NormalizedRequirement(
                requirement_id="education.level",
                category=RequirementCategory.EDUCATION,
                mandatory=True,
                expected={"level": job.required_education_level.value},
                comparison="ge_level",
            )
        )
    if job.required_education_field is not None:
        reqs.append(
            NormalizedRequirement(
                requirement_id="education.field",
                category=RequirementCategory.EDUCATION,
                mandatory=True,
                expected={"field": job.required_education_field},
                comparison="eq_field",
            )
        )
    return reqs


def _location_requirements(job: JobDescription) -> list[NormalizedRequirement]:
    # Location is a mandatory requirement only when the job specifies a location.
    # The candidate's preferred_locations and willing_to_relocate are evaluated
    # together — see evaluator for the combined logic.
    if job.job_location is None:
        return []
    return [
        NormalizedRequirement(
            requirement_id="location.primary",
            category=RequirementCategory.LOCATION,
            mandatory=True,
            expected={"location": job.job_location},
            comparison="location_compatible",
        )
    ]


def _work_mode_requirements(job: JobDescription) -> list[NormalizedRequirement]:
    if job.work_mode is None:
        return []
    return [
        NormalizedRequirement(
            requirement_id="work_mode.primary",
            category=RequirementCategory.WORK_MODE,
            mandatory=True,
            expected={"work_mode": job.work_mode.value},
            comparison="eq",
        )
    ]


def _notice_period_requirements(job: JobDescription) -> list[NormalizedRequirement]:
    if job.max_notice_period_days is None:
        return []
    return [
        NormalizedRequirement(
            requirement_id="notice_period.maximum",
            category=RequirementCategory.NOTICE_PERIOD,
            mandatory=True,
            expected={"maximum_days": job.max_notice_period_days},
            comparison="le",
        )
    ]


def _authorization_requirements(job: JobDescription) -> list[NormalizedRequirement]:
    if job.required_work_authorization is None:
        return []
    return [
        NormalizedRequirement(
            requirement_id="work_authorization.primary",
            category=RequirementCategory.WORK_AUTHORIZATION,
            mandatory=True,
            expected={"authorization": job.required_work_authorization.value},
            comparison="authorization_compatible",
        )
    ]


def _restriction_requirements(job: JobDescription) -> list[NormalizedRequirement]:
    reqs: list[NormalizedRequirement] = []
    for idx, restriction in enumerate(job.mandatory_restrictions):
        # Only supported restrictions reach here (enum-validated by Pydantic).
        # An unsupported mandatory restriction would be surfaced as
        # UNSUPPORTED_RESTRICTION; since the enum blocks unknown values at the
        # schema layer, the evaluator marks these as needing review when the
        # candidate cannot demonstrate the restriction.
        reqs.append(
            NormalizedRequirement(
                requirement_id=f"restriction.{restriction.value.lower()}.{idx}",
                category=RequirementCategory.RESTRICTION,
                mandatory=True,
                expected={"restriction": restriction.value},
                comparison="satisfies_restriction",
            )
        )
    return reqs


def run(state: WorkflowState) -> WorkflowState:
    """Extract normalized requirements from the job description."""
    assert state.job is not None
    job = state.job

    requirements: list[NormalizedRequirement] = []
    requirements.extend(_skill_requirements(job))
    requirements.extend(_experience_requirements(job))
    requirements.extend(_education_requirements(job))
    requirements.extend(_location_requirements(job))
    requirements.extend(_work_mode_requirements(job))
    requirements.extend(_notice_period_requirements(job))
    requirements.extend(_authorization_requirements(job))
    requirements.extend(_restriction_requirements(job))

    state.normalized_requirements = requirements
    state.mark_stage(STAGE_NAME)
    return state
