"""Deterministic, transparent confidence and matching score calculation.

Definitions (per spec section 11):

  Confidence Score = Resolved Applicable Mandatory Requirements
                       / Total Applicable Mandatory Requirements

  Matching Score   = Passed Applicable Mandatory Requirements
                       / Total Applicable Mandatory Requirements

A requirement is *resolved* if its status is PASS or FAIL.
UNKNOWN and CONFLICT are *unresolved*.

For zero applicable mandatory requirements, both scores are 0.0 and the
decision is NEEDS_REVIEW. This is documented as an architectural assumption.
"""
from __future__ import annotations

from app.schemas.requirement import RequirementEvaluation, RequirementStatus


def compute_counts(evaluations: list[RequirementEvaluation]) -> dict[str, int]:
    """Compute the six integer counts from a list of evaluations."""
    counts = {
        "total_mandatory": 0,
        "passed": 0,
        "failed": 0,
        "unknown": 0,
        "conflicting": 0,
        "optional_satisfied": 0,
    }
    for ev in evaluations:
        if ev.mandatory:
            counts["total_mandatory"] += 1
            if ev.status is RequirementStatus.PASS:
                counts["passed"] += 1
            elif ev.status is RequirementStatus.FAIL:
                counts["failed"] += 1
            elif ev.status is RequirementStatus.UNKNOWN:
                counts["unknown"] += 1
            elif ev.status is RequirementStatus.CONFLICT:
                counts["conflicting"] += 1
        else:
            if ev.status is RequirementStatus.PASS:
                counts["optional_satisfied"] += 1
    return counts


def compute_scores(counts: dict[str, int]) -> tuple[float, float]:
    """Return (confidence_score, matching_score).

    Rounding: rounded to 4 decimal places for stable, deterministic output.
    Zero-denominator handling: returns (0.0, 0.0) when total_mandatory == 0.
    """
    total = counts["total_mandatory"]
    if total == 0:
        return 0.0, 0.0
    resolved = counts["passed"] + counts["failed"]
    confidence = round(resolved / total, 4)
    matching = round(counts["passed"] / total, 4)
    return confidence, matching
