"""Request-scoped workflow state.

This is a mutable dataclass carried through the workflow. It is *never*
shared across requests and *never* persisted. Each request constructs a
fresh instance, mutates it stage-by-stage, and discards it.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from app.schemas.candidate import CandidateProfile
from app.schemas.job import JobDescription
from app.schemas.requirement import (
    EligibilityDecision,
    NormalizedRequirement,
    RequirementEvaluation,
)


@dataclass
class WorkflowState:
    """Per-request workflow state container."""

    # Inputs
    candidate: CandidateProfile | None = None
    job: JobDescription | None = None

    # Stage outputs
    normalized_requirements: list[NormalizedRequirement] = field(default_factory=list)
    evaluations: list[RequirementEvaluation] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)
    security_warnings: list[str] = field(default_factory=list)

    # Scores
    confidence_score: float = 0.0
    matching_score: float = 0.0
    counts: dict[str, int] = field(
        default_factory=lambda: {
            "total_mandatory": 0,
            "passed": 0,
            "failed": 0,
            "unknown": 0,
            "conflicting": 0,
            "optional_satisfied": 0,
        }
    )

    # Decision
    proposed_decision: EligibilityDecision | None = None
    verified_decision: EligibilityDecision | None = None
    decision_verified: bool = False

    # Trace
    completed_stages: list[str] = field(default_factory=list)

    # Evaluation id assigned at request time
    evaluation_id: str = ""

    def mark_stage(self, stage: str) -> None:
        if stage not in self.completed_stages:
            self.completed_stages.append(stage)
