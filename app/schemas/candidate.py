"""Candidate profile schema.

Semantics of nullable fields (documented in README and INTERVIEW_GUIDE):

  * `field: None`  — information is **unknown** (drives UNKNOWN requirement status).
  * `field: []`    — information is **known to be empty** (e.g., declared no skills).
  * `field: 0`     — information is **known to be zero** (e.g., zero experience).

These three states are deliberately distinct and drive different evaluation
paths. They must never be collapsed.
"""
from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import settings
from app.schemas.restriction import EmploymentRestriction


class EducationLevel(StrEnum):
    """Ordered education levels. Higher index = higher qualification."""

    HIGH_SCHOOL = "HIGH_SCHOOL"
    DIPLOMA = "DIPLOMA"
    BACHELORS = "BACHELORS"
    MASTERS = "MASTERS"
    DOCTORATE = "DOCTORATE"


class WorkMode(StrEnum):
    ON_SITE = "ON_SITE"
    HYBRID = "HYBRID"
    REMOTE = "REMOTE"


class WorkAuthorization(StrEnum):
    """Synthetic authorization vocabulary. Not a legal determination."""

    AUTHORIZED = "AUTHORIZED"  # candidate is authorized to work in the job's country
    NOT_AUTHORIZED = "NOT_AUTHORIZED"
    REQUIRES_SPONSORSHIP = "REQUIRES_SPONSORSHIP"


class CandidateProfile(BaseModel):
    """Structured synthetic candidate profile."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    candidate_id: str = Field(..., min_length=1, max_length=settings.max_string_length)
    skills: list[str] | None = Field(
        default=None,
        description="Technical skills. None=unknown, []=declared none.",
    )
    experience_months: int | None = Field(
        default=None,
        ge=0,
        le=12 * 100,  # 100 years sanity ceiling
        description="Total work experience in integer months. None=unknown.",
    )
    relevant_experience_months: int | None = Field(
        default=None,
        ge=0,
        le=12 * 100,
        description="Relevant work experience in months. Optional; None=unknown.",
    )
    education_level: EducationLevel | None = None
    education_field: str | None = Field(default=None, max_length=settings.max_string_length)
    preferred_locations: list[str] | None = None
    willing_to_relocate: bool | None = None
    work_mode_preference: WorkMode | None = None
    notice_period_days: int | None = Field(default=None, ge=0, le=365)
    work_authorization: WorkAuthorization | None = None
    # Structured per-restriction attestations. Keys are EmploymentRestriction
    # values; values are strict booleans. An empty dict (default) means no
    # attestations have been declared — the evaluator treats each mandatory
    # restriction as UNKNOWN in that case. ``True`` → PASS, ``False`` → FAIL.
    restriction_attestations: dict[EmploymentRestriction, bool] = Field(default_factory=dict)
    # Optional, fully untrusted free-text. Never influences the decision.
    notes: str | None = Field(default=None, max_length=settings.max_string_length)

    @field_validator("skills", "preferred_locations")
    @classmethod
    def _bound_collection(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        if len(v) > settings.max_collection_items:
            raise ValueError("collection exceeds maximum permitted items")
        return v

    @field_validator("skills", "preferred_locations")
    @classmethod
    def _no_blank_strings(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        cleaned = [s for s in v if s and s.strip()]
        if len(cleaned) != len(v):
            raise ValueError("blank strings are not permitted in collections")
        return v
