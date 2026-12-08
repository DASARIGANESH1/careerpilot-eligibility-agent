"""Normalized requirement and evaluation-result schemas."""
from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class RequirementCategory(StrEnum):
    SKILL = "skill"
    EXPERIENCE = "experience"
    EDUCATION = "education"
    LOCATION = "location"
    WORK_MODE = "work_mode"
    NOTICE_PERIOD = "notice_period"
    WORK_AUTHORIZATION = "work_authorization"
    RESTRICTION = "restriction"


class RequirementStatus(StrEnum):
    PASS = "PASS"
    FAIL = "FAIL"
    UNKNOWN = "UNKNOWN"
    CONFLICT = "CONFLICT"


class EligibilityDecision(StrEnum):
    ELIGIBLE = "ELIGIBLE"
    NOT_ELIGIBLE = "NOT_ELIGIBLE"
    NEEDS_REVIEW = "NEEDS_REVIEW"


# Stable, machine-readable reason codes (per spec section 10).
REASON_CODES = frozenset(
    {
        "MANDATORY_SKILL_MATCH",
        "MANDATORY_SKILL_MISSING",
        "SKILLS_UNKNOWN",
        "OPTIONAL_SKILL_MATCH",
        "OPTIONAL_SKILL_MISSING",
        "INSUFFICIENT_EXPERIENCE",
        "EXPERIENCE_REQUIREMENT_MET",
        "EXPERIENCE_UNKNOWN",
        "EDUCATION_REQUIREMENT_MET",
        "EDUCATION_MISMATCH",
        "EDUCATION_UNKNOWN",
        "LOCATION_MISMATCH",
        "LOCATION_UNKNOWN",
        "LOCATION_REQUIREMENT_MET",
        "WORK_MODE_MISMATCH",
        "WORK_MODE_UNKNOWN",
        "WORK_MODE_MATCH",
        "WORK_AUTHORIZATION_MISSING",
        "WORK_AUTHORIZATION_MISMATCH",
        "WORK_AUTHORIZATION_UNKNOWN",
        "WORK_AUTHORIZATION_MATCH",
        "NOTICE_PERIOD_EXCEEDED",
        "NOTICE_PERIOD_MET",
        "NOTICE_PERIOD_UNKNOWN",
        "CONFLICTING_REQUIREMENTS",
        "UNSUPPORTED_RESTRICTION",
        "RESTRICTION_SATISFIED",
        "RESTRICTION_NOT_SATISFIED",
        "RESTRICTION_UNKNOWN",
        "UNTRUSTED_INSTRUCTION_DETECTED",
        "INSUFFICIENT_JOB_REQUIREMENTS",
    }
)


class NormalizedRequirement(BaseModel):
    """An individually evaluable requirement derived from a job."""

    model_config = ConfigDict(extra="forbid")

    requirement_id: str
    category: RequirementCategory
    mandatory: bool
    expected: dict[str, Any] = Field(default_factory=dict)
    comparison: str  # e.g. "ge", "le", "in", "eq", "satisfies_restriction"


class RequirementEvaluation(BaseModel):
    """The result of evaluating a single normalized requirement."""

    model_config = ConfigDict(extra="forbid")

    requirement_id: str
    category: RequirementCategory
    mandatory: bool
    expected: dict[str, Any] = Field(default_factory=dict)
    observed: dict[str, Any] = Field(default_factory=dict)
    status: RequirementStatus
    reason_code: str
    explanation: str
