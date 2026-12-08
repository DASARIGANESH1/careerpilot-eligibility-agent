"""Decision Verification Agent.

Independently re-derives the final decision from the structured evaluation
results — it does *not* trust the evaluator's proposed decision. If the
evaluator's proposal violates any documented invariant, the verifier rejects
it and substitutes a safe outcome (NEEDS_REVIEW).

Invariants enforced:
  * ELIGIBLE cannot contain failed mandatory requirements.
  * ELIGIBLE cannot contain unresolved (UNKNOWN) mandatory requirements.
  * ELIGIBLE cannot contain contradictory (CONFLICT) mandatory requirements.
  * NOT_ELIGIBLE requires at least one mandatory FAIL (and no material conflict).
  * NEEDS_REVIEW is always safe — the verifier may downgrade to it.
  * High matching score cannot override a mandatory failure.
  * Empty mandatory requirements -> NEEDS_REVIEW (never ELIGIBLE).
"""
from __future__ import annotations

from app.schemas.requirement import EligibilityDecision, RequirementStatus
from app.services.state import WorkflowState

STAGE_NAME = "DECISION_VERIFIED"


def _independent_derivation(state: WorkflowState) -> EligibilityDecision:
    """Re-derive the correct decision purely from evaluation results + conflicts."""
    if state.conflicts:
        return EligibilityDecision.NEEDS_REVIEW

    mandatory = [e for e in state.evaluations if e.mandatory]
    if not mandatory:
        return EligibilityDecision.NEEDS_REVIEW

    has_fail = any(e.status is RequirementStatus.FAIL for e in mandatory)
    has_unknown = any(e.status is RequirementStatus.UNKNOWN for e in mandatory)
    has_conflict = any(e.status is RequirementStatus.CONFLICT for e in mandatory)

    if has_conflict:
        return EligibilityDecision.NEEDS_REVIEW
    if has_fail:
        return EligibilityDecision.NOT_ELIGIBLE
    if has_unknown:
        return EligibilityDecision.NEEDS_REVIEW
    return EligibilityDecision.ELIGIBLE


def _is_consistent(proposed: EligibilityDecision, derived: EligibilityDecision) -> bool:
    """The evaluator's proposal is consistent only if it matches the derivation."""
    return proposed is derived


def run(state: WorkflowState) -> WorkflowState:
    """Verify the proposed decision and record the verified decision."""
    derived = _independent_derivation(state)
    proposed = state.proposed_decision

    if proposed is None:
        # Evaluator failed to propose; fail safe.
        state.verified_decision = EligibilityDecision.NEEDS_REVIEW
        state.decision_verified = False
    elif _is_consistent(proposed, derived):
        state.verified_decision = derived
        state.decision_verified = True
    else:
        # Inconsistent — substitute the safe derived decision and mark as
        # not verified to surface the integrity issue.
        state.verified_decision = derived
        state.decision_verified = False

    state.mark_stage(STAGE_NAME)
    return state


# ---------------------------------------------------------------------------
# Test helper: deliberately inject an inconsistent proposed decision.
# Used by adversarial verifier tests.
# ---------------------------------------------------------------------------

def verify_with_injected_proposal(
    state: WorkflowState, injected: EligibilityDecision
) -> WorkflowState:
    """Inject a (possibly wrong) proposed decision and run verification.

    This is intended for tests that exercise the verifier's rejection logic.
    Production code never calls this.
    """
    state.proposed_decision = injected
    return run(state)
