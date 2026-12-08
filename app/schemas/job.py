"""Job description schema and supporting enums."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.config import settings
from app.schemas.candidate import EducationLevel, WorkAuthorization, WorkMode
from app.schemas.restriction import EmploymentRestriction

# Re-export for backward compatibility — existing imports of the form
# ``from app.schemas.job import EmploymentRestriction`` continue to work.
__all__ = ["EmploymentRestriction", "JobDescription"]


class JobDescription(BaseModel):
    """Structured synthetic job description."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    job_id: str = Field(..., min_length=1, max_length=settings.max_string_length)
    job_title: str = Field(..., min_length=1, max_length=settings.max_string_length)

    # Skills
    mandatory_skills: list[str] = Field(default_factory=list)
    optional_skills: list[str] = Field(default_factory=list)

    # Experience (months)
    min_experience_months: int | None = Field(default=None, ge=0, le=12 * 100)
    max_experience_months: int | None = Field(default=None, ge=0, le=12 * 100)

    # Education
    required_education_level: EducationLevel | None = None
    required_education_field: str | None = Field(default=None, max_length=settings.max_string_length)

    # Logistics
    job_location: str | None = Field(default=None, max_length=settings.max_string_length)
    work_mode: WorkMode | None = None
    max_notice_period_days: int | None = Field(default=None, ge=0, le=365)

    # Authorization
    required_work_authorization: WorkAuthorization | None = None

    # Restrictions — list of supported mandatory employment restrictions
    mandatory_restrictions: list[EmploymentRestriction] = Field(default_factory=list)

    # Optional free-text — never overrides structured fields
    description_text: str | None = Field(default=None, max_length=settings.max_string_length)

    @field_validator("mandatory_skills", "optional_skills", "mandatory_restrictions")
    @classmethod
    def _bound_collection(cls, v: list[object]) -> list[object]:
        if len(v) > settings.max_collection_items:
            raise ValueError("collection exceeds maximum permitted items")
        return v

    @field_validator("mandatory_skills", "optional_skills")
    @classmethod
    def _no_blank_skill_strings(cls, v: list[str]) -> list[str]:
        cleaned = [s for s in v if s and s.strip()]
        if len(cleaned) != len(v):
            raise ValueError("blank strings are not permitted in skill lists")
        return v

    @model_validator(mode="after")
    def _check_experience_bounds(self) -> JobDescription:
        if (
            self.min_experience_months is not None
            and self.max_experience_months is not None
            and self.min_experience_months > self.max_experience_months
        ):
            # We do not raise here — the conflict detector handles this so
            # that the conflict is surfaced as a structured NEEDS_REVIEW
            # decision rather than an HTTP 422. We leave the values intact.
            pass
        return self
