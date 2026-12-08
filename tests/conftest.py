"""Pytest fixtures shared across the test suite."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.schemas.candidate import CandidateProfile
from app.schemas.job import JobDescription


@pytest.fixture()
def client() -> TestClient:
    """FastAPI test client."""
    return TestClient(app)


@pytest.fixture()
def base_candidate_payload() -> dict[str, Any]:
    """A fully-qualified, eligible candidate payload."""
    return {
        "candidate_id": "candidate-001",
        "skills": ["Python", "React", "PostgreSQL"],
        "experience_months": 36,
        "relevant_experience_months": 30,
        "education_level": "BACHELORS",
        "education_field": "Computer Science",
        "preferred_locations": ["Bengaluru"],
        "willing_to_relocate": False,
        "work_mode_preference": "HYBRID",
        "notice_period_days": 30,
        "work_authorization": "AUTHORIZED",
    }


@pytest.fixture()
def base_job_payload() -> dict[str, Any]:
    """A fully-qualified, matchable job payload."""
    return {
        "job_id": "job-001",
        "job_title": "Backend Engineer",
        "mandatory_skills": ["Python", "PostgreSQL"],
        "optional_skills": ["React"],
        "min_experience_months": 24,
        "max_experience_months": 120,
        "required_education_level": "BACHELORS",
        "required_education_field": "Computer Science",
        "job_location": "Bengaluru",
        "work_mode": "HYBRID",
        "max_notice_period_days": 60,
        "required_work_authorization": "AUTHORIZED",
        "mandatory_restrictions": [],
    }


@pytest.fixture()
def eligible_candidate(base_candidate_payload: dict[str, Any]) -> CandidateProfile:
    return CandidateProfile.model_validate(base_candidate_payload)


@pytest.fixture()
def matching_job(base_job_payload: dict[str, Any]) -> JobDescription:
    return JobDescription.model_validate(base_job_payload)


def make_candidate(**overrides: Any) -> CandidateProfile:
    """Helper for tests that want a customized candidate."""
    base = {
        "candidate_id": "candidate-test",
        "skills": ["Python"],
        "experience_months": 36,
        "education_level": "BACHELORS",
        "preferred_locations": ["Bengaluru"],
        "willing_to_relocate": False,
        "work_mode_preference": "HYBRID",
        "notice_period_days": 30,
        "work_authorization": "AUTHORIZED",
    }
    base.update(overrides)
    return CandidateProfile.model_validate(base)


def make_job(**overrides: Any) -> JobDescription:
    """Helper for tests that want a customized job."""
    base = {
        "job_id": "job-test",
        "job_title": "Engineer",
        "mandatory_skills": ["Python"],
        "optional_skills": [],
        "min_experience_months": 24,
        "required_education_level": "BACHELORS",
        "job_location": "Bengaluru",
        "work_mode": "HYBRID",
        "max_notice_period_days": 60,
        "required_work_authorization": "AUTHORIZED",
        "mandatory_restrictions": [],
    }
    base.update(overrides)
    return JobDescription.model_validate(base)


def deep_merge_payloads(
    candidate: dict[str, Any], job: dict[str, Any]
) -> dict[str, Any]:
    """Wrap candidate+job into the API request envelope, deep-copied."""
    return {"candidate": deepcopy(candidate), "job": deepcopy(job)}
