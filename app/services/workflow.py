"""Workflow Orchestrator.

Runs the five agents in strict order, computes scores after evaluation, and
hands the verified state to the responder. This is a *deterministic,
sequential* workflow — not an autonomous LLM multi-agent system.
"""
from __future__ import annotations

import uuid

from app.agents import evaluator, extractor, responder, validator, verifier
from app.schemas.candidate import CandidateProfile
from app.schemas.job import JobDescription
from app.schemas.response import EvaluationResponse
from app.services.conflicts import detect_conflicts
from app.services.scoring import compute_counts, compute_scores
from app.services.state import WorkflowState


def evaluate(
    candidate: CandidateProfile,
    job: JobDescription,
    *,
    evaluation_id: str | None = None,
) -> EvaluationResponse:
    """Run the full eligibility workflow and return the final response."""
    state = WorkflowState(
        candidate=candidate,
        job=job,
        evaluation_id=evaluation_id or f"eval-{uuid.uuid4().hex[:12]}",
    )

    # Stage 1: input validation + advisory security inspection
    state = validator.run(state)

    # Stage 2: detect material conflicts in the job requirements
    state.conflicts = detect_conflicts(state.job)

    # Stage 3: extract normalized requirements
    state = extractor.run(state)

    # Stage 4: evaluate each requirement + propose a decision
    state = evaluator.run(state)

    # Stage 5: compute scores from the evaluations
    state.counts = compute_counts(state.evaluations)
    state.confidence_score, state.matching_score = compute_scores(state.counts)

    # Stage 6: independently verify the proposed decision
    state = verifier.run(state)

    # Stage 7: generate the response (raises if verification was skipped)
    return responder.run(state)
