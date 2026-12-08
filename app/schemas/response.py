"""API response schemas."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.requirement import EligibilityDecision, RequirementEvaluation


class RequirementCounts(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_mandatory: int = 0
    passed: int = 0
    failed: int = 0
    unknown: int = 0
    conflicting: int = 0
    optional_satisfied: int = 0


class EvaluationResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evaluation_id: str
    candidate_id: str
    job_id: str
    decision: EligibilityDecision
    confidence_score: float
    matching_score: float
    supporting_reasons: list[str] = Field(default_factory=list)
    missing_qualifications: list[str] = Field(default_factory=list)
    unresolved_information: list[str] = Field(default_factory=list)
    detected_conflicts: list[str] = Field(default_factory=list)
    security_warnings: list[str] = Field(default_factory=list)
    requirement_counts: RequirementCounts
    requirement_evaluations: list[RequirementEvaluation]
    decision_verified: bool
    workflow_trace: list[str]


class HealthResponse(BaseModel):
    status: str
    version: str


class ErrorBody(BaseModel):
    error: str
    message: str
