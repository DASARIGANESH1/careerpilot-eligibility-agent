"""Conflict detection for contradictory job requirements.

The detector runs *before* eligibility evaluation. Any detected conflict
short-circuits the decision to NEEDS_REVIEW (Rule 1 of the precedence policy).
"""
from __future__ import annotations

from app.schemas.job import JobDescription
from app.schemas.requirement import RequirementCategory


def detect_conflicts(job: JobDescription) -> list[str]:
    """Return a list of human-readable conflict descriptions.

    Currently detects:
      * min_experience_months > max_experience_months (material contradiction).
    """
    conflicts: list[str] = []

    if (
        job.min_experience_months is not None
        and job.max_experience_months is not None
        and job.min_experience_months > job.max_experience_months
    ):
        conflicts.append(
            "Job specifies contradictory experience bounds: "
            f"min={job.min_experience_months} months > "
            f"max={job.max_experience_months} months."
        )

    return conflicts


def has_material_conflict_in_category(
    category: RequirementCategory,
    conflicts: list[str],
) -> bool:
    """Whether any recorded conflict belongs to the given category.

    Used by the evaluator when assigning CONFLICT status to individual
    requirements that participate in a known contradiction.
    """
    if category is RequirementCategory.EXPERIENCE:
        return any("experience" in c.lower() for c in conflicts)
    return False
