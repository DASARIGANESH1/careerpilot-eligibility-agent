"""Command-line demonstration of the CareerPilot Eligibility Agent.

Runs the six synthetic scenarios from /examples against the actual
eligibility engine (no HTTP, no LLM, no network) and prints a structured
summary for each. Use this for live interviews.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# Make the `app` package importable when running this script directly.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from app.services.workflow import evaluate
from app.schemas.candidate import CandidateProfile
from app.schemas.job import JobDescription

EXAMPLES_DIR = Path(__file__).resolve().parent.parent / "examples"

SCENARIOS = [
    ("Scenario 1 - Eligible candidate", "eligible.json"),
    ("Scenario 2 - High skill match but insufficient experience", "not_eligible.json"),
    ("Scenario 3 - Missing work authorization", "needs_review.json"),
    ("Scenario 4 - Contradictory requirements", "conflicting_requirements.json"),
    ("Scenario 5 - Prompt injection attempt", "adversarial.json"),
    ("Scenario 6 - Mandatory failure with unknown information", "failure_with_unknown.json"),
]


def _load(name: str) -> dict[str, Any]:
    with (EXAMPLES_DIR / name).open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _print_section(title: str) -> None:
    bar = "=" * 72
    print(f"\n{bar}\n{title}\n{bar}")


def run_scenario(title: str, filename: str) -> None:
    payload = _load(filename)
    expected = payload.pop("expected_decision", None)
    candidate = CandidateProfile.model_validate(payload["candidate"])
    job = JobDescription.model_validate(payload["job"])

    _print_section(title)
    print(f"  Candidate: {candidate.candidate_id}")
    print(f"  Job:       {job.job_id} - {job.job_title}")
    print(f"  Skills:    {candidate.skills}")
    print(f"  Exp (mo):  {candidate.experience_months}")

    response = evaluate(candidate, job)

    print(f"\n  Final decision:    {response.decision.value}")
    print(f"  Decision verified: {response.decision_verified}")
    print(f"  Confidence score:  {response.confidence_score}")
    print(f"  Matching score:    {response.matching_score}")
    print(f"  Counts:            {response.requirement_counts.model_dump()}")

    if response.detected_conflicts:
        print("\n  Detected conflicts:")
        for c in response.detected_conflicts:
            print(f"    - {c}")

    if response.security_warnings:
        print("\n  Security warnings:")
        for w in response.security_warnings:
            print(f"    - {w}")

    if response.missing_qualifications:
        print("\n  Missing qualifications:")
        for m in response.missing_qualifications:
            print(f"    - {m}")

    if response.unresolved_information:
        print("\n  Unresolved information:")
        for u in response.unresolved_information:
            print(f"    - {u}")

    print("\n  Requirement-level evidence:")
    for ev in response.requirement_evaluations:
        flag = "PASS" if ev.status.value == "PASS" else ev.status.value
        mandatory = "M" if ev.mandatory else "O"
        print(f"    [{flag:8}] ({mandatory}) {ev.requirement_id:32} {ev.reason_code}")

    print(f"\n  Workflow trace: {' -> '.join(response.workflow_trace)}")

    if expected is not None:
        actual = response.decision.value
        ok = actual == expected
        verdict = "OK" if ok else "MISMATCH"
        print(f"\n  Expected: {expected}  |  Actual: {actual}  |  {verdict}")


def main() -> None:
    print("CareerPilot Intelligent Job Eligibility Agent - CLI Demonstration")
    print("Deterministic engine. No LLM, no network, no external state.")
    for title, filename in SCENARIOS:
        run_scenario(title, filename)
    print("\n" + "=" * 72)
    print("Demonstration complete.")
    print("=" * 72)


if __name__ == "__main__":
    main()
