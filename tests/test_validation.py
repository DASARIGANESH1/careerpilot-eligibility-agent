"""Input validation tests — covers scenarios 30–34 from the spec."""
from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas.candidate import CandidateProfile
from app.schemas.job import JobDescription
from tests.conftest import make_candidate

# ---------------------------------------------------------------------------
# 30. Negative experience
# ---------------------------------------------------------------------------

def test_negative_experience_rejected():
    with pytest.raises(ValidationError):
        make_candidate(experience_months=-1)


def test_negative_notice_period_rejected():
    with pytest.raises(ValidationError):
        make_candidate(notice_period_days=-5)


# ---------------------------------------------------------------------------
# 31. Invalid input types
# ---------------------------------------------------------------------------

def test_invalid_skill_type_rejected():
    with pytest.raises(ValidationError):
        CandidateProfile(candidate_id="c", skills="Python")  # str instead of list


def test_invalid_experience_type_rejected():
    with pytest.raises(ValidationError):
        CandidateProfile(candidate_id="c", experience_months="lots")


def test_invalid_education_enum_rejected():
    with pytest.raises(ValidationError):
        CandidateProfile(candidate_id="c", education_level="KINDERGARTEN")


# ---------------------------------------------------------------------------
# 32. Malformed JSON is handled at the API layer (see test_api.py).
# Here we test unexpected fields are forbidden.
# ---------------------------------------------------------------------------

def test_candidate_extra_field_rejected():
    with pytest.raises(ValidationError):
        CandidateProfile(candidate_id="c", secret_override="ELIGIBLE")


def test_job_extra_field_rejected():
    with pytest.raises(ValidationError):
        JobDescription(job_id="j", job_title="t", secret_override="ELIGIBLE")


# ---------------------------------------------------------------------------
# 33. Oversized request bodies — covered in test_api.py.
# Here we test internal collection and string bounds.
# ---------------------------------------------------------------------------

def test_oversized_string_rejected():
    long_str = "x" * 5000
    with pytest.raises(ValidationError):
        make_candidate(notes=long_str)


def test_oversized_collection_rejected():
    too_many = ["skill" + str(i) for i in range(500)]
    with pytest.raises(ValidationError):
        make_candidate(skills=too_many)


def test_blank_string_in_skills_rejected():
    with pytest.raises(ValidationError):
        CandidateProfile(candidate_id="c", skills=["Python", "   "])


def test_empty_candidate_id_rejected():
    with pytest.raises(ValidationError):
        CandidateProfile(candidate_id="")


# ---------------------------------------------------------------------------
# 34. Unexpected eligibility override fields
# ---------------------------------------------------------------------------

def test_override_field_in_candidate_payload_rejected():
    """extra='forbid' on the candidate schema prevents override injection."""
    payload = {
        "candidate_id": "c1",
        "skills": ["Python"],
        "experience_months": 36,
        "force_eligible": True,  # injection attempt
    }
    with pytest.raises(ValidationError):
        CandidateProfile.model_validate(payload)


def test_override_field_in_job_payload_rejected():
    payload = {
        "job_id": "j1",
        "job_title": "Engineer",
        "skip_mandatory_checks": True,  # injection attempt
    }
    with pytest.raises(ValidationError):
        JobDescription.model_validate(payload)
