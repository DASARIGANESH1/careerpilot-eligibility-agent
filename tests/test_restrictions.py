"""Employment restriction attestation tests.

Validates that ``_eval_restriction`` evaluates structured candidate
attestations instead of always returning UNKNOWN:

  * ``True``  attestation → PASS  (RESTRICTION_SATISFIED)
  * ``False`` attestation → FAIL  (RESTRICTION_NOT_SATISFIED)
  * Missing attestation   → UNKNOWN (RESTRICTION_UNKNOWN)
"""
from __future__ import annotations

from app.schemas.requirement import EligibilityDecision, RequirementStatus
from app.services.workflow import evaluate
from tests.conftest import make_candidate, make_job


def _restriction_eval(response, restriction_value: str):
    """Helper: pull the restriction evaluation for a given restriction value."""
    return next(
        e for e in response.requirement_evaluations
        if e.category.value == "restriction"
        and e.expected.get("restriction") == restriction_value
    )


def test_restriction_attestation_true_produces_pass():
    """A candidate who attests True to a mandatory restriction must PASS it."""
    c = make_candidate(restriction_attestations={"DRIVERS_LICENSE": True})
    j = make_job(mandatory_restrictions=["DRIVERS_LICENSE"])
    r = evaluate(c, j)
    ev = _restriction_eval(r, "DRIVERS_LICENSE")
    assert ev.status is RequirementStatus.PASS
    assert ev.reason_code == "RESTRICTION_SATISFIED"
    assert r.decision is EligibilityDecision.ELIGIBLE


def test_restriction_attestation_false_produces_fail():
    """A candidate who attests False to a mandatory restriction must FAIL it."""
    c = make_candidate(restriction_attestations={"DRIVERS_LICENSE": False})
    j = make_job(mandatory_restrictions=["DRIVERS_LICENSE"])
    r = evaluate(c, j)
    ev = _restriction_eval(r, "DRIVERS_LICENSE")
    assert ev.status is RequirementStatus.FAIL
    assert ev.reason_code == "RESTRICTION_NOT_SATISFIED"
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE


def test_restriction_attestation_missing_produces_unknown():
    """A candidate with no attestation for a mandatory restriction must produce UNKNOWN."""
    c = make_candidate()
    j = make_job(mandatory_restrictions=["DRIVERS_LICENSE"])
    r = evaluate(c, j)
    ev = _restriction_eval(r, "DRIVERS_LICENSE")
    assert ev.status is RequirementStatus.UNKNOWN
    assert ev.reason_code == "RESTRICTION_UNKNOWN"
    assert r.decision is EligibilityDecision.NEEDS_REVIEW


def test_restriction_attestations_evaluated_independently():
    """Multiple mandatory restrictions must each be evaluated independently:
    one satisfied, one not satisfied, one missing → NOT_ELIGIBLE (one FAIL
    dominates per precedence Rule 2)."""
    c = make_candidate(
        restriction_attestations={
            "DRIVERS_LICENSE": True,    # PASS
            "SHIFT_WORK": False,        # FAIL
            # ON_CALL missing            # UNKNOWN
        }
    )
    j = make_job(
        mandatory_restrictions=["DRIVERS_LICENSE", "SHIFT_WORK", "ON_CALL"]
    )
    r = evaluate(c, j)
    drivers = _restriction_eval(r, "DRIVERS_LICENSE")
    shift = _restriction_eval(r, "SHIFT_WORK")
    on_call = _restriction_eval(r, "ON_CALL")
    assert drivers.status is RequirementStatus.PASS
    assert drivers.reason_code == "RESTRICTION_SATISFIED"
    assert shift.status is RequirementStatus.FAIL
    assert shift.reason_code == "RESTRICTION_NOT_SATISFIED"
    assert on_call.status is RequirementStatus.UNKNOWN
    assert on_call.reason_code == "RESTRICTION_UNKNOWN"
    # Rule 2: a definitive mandatory FAIL drives NOT_ELIGIBLE even though
    # another restriction is UNKNOWN.
    assert r.decision is EligibilityDecision.NOT_ELIGIBLE
