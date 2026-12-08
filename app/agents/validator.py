"""Input Validation Agent.

Performs advisory prompt-injection inspection on untrusted free-text fields
and surfaces them as security warnings. The structured schemas themselves are
already validated by Pydantic before this agent runs.

Important: suspicious-text detection is *advisory only*. It does NOT influence
the decision and does NOT reject the request.
"""
from __future__ import annotations

from app.core.security import inspect_untrusted_text
from app.services.state import WorkflowState

STAGE_NAME = "INPUT_VALIDATED"


def run(state: WorkflowState) -> WorkflowState:
    """Validate inputs (post-Pydantic) and record security warnings."""
    assert state.candidate is not None, "candidate must be set before validation"
    assert state.job is not None, "job must be set before validation"

    # Advisory security inspection of untrusted free-text fields.
    warnings: list[str] = []

    cand_note = inspect_untrusted_text(state.candidate.notes)
    if cand_note.suspicious:
        warnings.append(
            "Suspicious instruction-like text detected in candidate notes. "
            "Untrusted text was ignored by the decision engine."
        )

    job_desc = inspect_untrusted_text(state.job.description_text)
    if job_desc.suspicious:
        warnings.append(
            "Suspicious instruction-like text detected in job description text. "
            "Untrusted text was ignored by the decision engine."
        )

    state.security_warnings = warnings
    state.mark_stage(STAGE_NAME)
    return state
