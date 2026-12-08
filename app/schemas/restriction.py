"""Shared employment-restriction enum.

Lives in its own module so that both ``app.schemas.candidate`` and
``app.schemas.job`` can import it without creating a circular dependency
(``job`` already imports from ``candidate``).
"""
from __future__ import annotations

from enum import StrEnum


class EmploymentRestriction(StrEnum):
    """Supported mandatory employment restrictions.

    Any mandatory restriction outside this vocabulary is rejected by the
    Pydantic schema layer (``extra="forbid"`` + enum validation) and surfaces
    as a 422 validation error. Supported-but-unverifiable restrictions (no
    candidate attestation) surface as ``UNKNOWN`` → ``NEEDS_REVIEW``.
    """

    DRIVERS_LICENSE = "DRIVERS_LICENSE"
    SHIFT_WORK = "SHIFT_WORK"
    ON_CALL = "ON_CALL"
    TRAVEL_REQUIRED = "TRAVEL_REQUIRED"
    BACKGROUND_CHECK = "BACKGROUND_CHECK"
