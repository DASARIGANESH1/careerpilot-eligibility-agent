"""Normalization utilities for skills, locations, education, and text.

The skill normalizer is the most security-sensitive piece of the system:
substring matching is explicitly forbidden (Java must not match JavaScript).
We use exact, normalized comparison with an explicit, documented alias map.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache

from app.schemas.candidate import EducationLevel

# ---------------------------------------------------------------------------
# Text normalization
# ---------------------------------------------------------------------------

@lru_cache(maxsize=4096)
def normalize_text(value: str) -> str:
    """Normalize a free-text token for comparison.

    Applies (in order): NFKC unicode normalization, lowercasing, collapse
    of internal whitespace, and stripping of leading/trailing whitespace.
    """
    if not value:
        return ""
    nfkc = unicodedata.normalize("NFKC", value)
    collapsed = re.sub(r"\s+", " ", nfkc)
    return collapsed.strip().lower()


def normalize_location(value: str) -> str:
    """Normalize a location string for comparison.

    Locations are compared as normalized text. The system does *not* perform
    geographic reasoning — "Bengaluru" and "Bangalore" are different tokens
    unless added to an explicit alias map (kept deliberately tiny).
    """
    return normalize_text(value)


# ---------------------------------------------------------------------------
# Skill alias map (explicit, documented, deliberately tiny)
# ---------------------------------------------------------------------------

# Each entry maps one or more canonical spellings to a single canonical key.
# Adding an alias is a deliberate, reviewable change — never automatic.
_SKILL_ALIASES: dict[str, str] = {
    # Frontend
    "react": "react",
    "react.js": "react",
    "reactjs": "react",
    "react js": "react",
    "vue": "vue",
    "vue.js": "vue",
    "vuejs": "vue",
    "angular": "angular",
    "angular.js": "angular",
    "angularjs": "angular",
    # Backend
    "node.js": "node.js",
    "nodejs": "node.js",
    "node js": "node.js",
    "express": "express",
    "express.js": "express",
    # Databases
    "postgresql": "postgresql",
    "postgres": "postgresql",
    "mongo": "mongodb",
    "mongodb": "mongodb",
    "mysql": "mysql",
    "redis": "redis",
    # Cloud / DevOps
    "kubernetes": "kubernetes",
    "k8s": "kubernetes",
    "terraform": "terraform",
    "docker": "docker",
    # Languages — intentionally NOT aliasing C/C++ or Java/JavaScript
    "python": "python",
    "python3": "python",
    "golang": "go",
    "go": "go",
    "typescript": "typescript",
    "ts": "typescript",
}


def canonical_skill(skill: str) -> str:
    """Return the canonical form of a skill name.

    Lookup order:
      1. Explicit alias map (after normalization).
      2. Normalized form of the input (no alias).

    Critically, this function does *not* perform prefix or substring matching.
    Therefore "java" and "javascript" map to distinct canonical forms, as do
    "c" and "c++".
    """
    norm = normalize_text(skill)
    if not norm:
        return ""
    return _SKILL_ALIASES.get(norm, norm)


def skill_set(skills: list[str] | None) -> set[str] | None:
    """Return a deduplicated set of canonical skills.

    Returns None when the input is None (semantically: unknown skills).
    Returns an empty set when the input is an empty list (semantically:
    known-to-have-no-skills).
    """
    if skills is None:
        return None
    return {canonical_skill(s) for s in skills if s and s.strip()}


def skills_satisfy(required: list[str], available: set[str] | None) -> tuple[bool, list[str]]:
    """Check whether `available` covers every skill in `required`.

    Returns (all_matched, missing_canonical_forms). When `available` is None
    (unknown), returns (False, []) and the caller is responsible for raising
    the UNKNOWN status — this function only reports the structural check.
    """
    if available is None:
        return False, []
    required_canonical = {canonical_skill(s) for s in required}
    missing = sorted(required_canonical - available)
    return (not missing), missing


# ---------------------------------------------------------------------------
# Education comparison
# ---------------------------------------------------------------------------

_EDUCATION_ORDER: dict[EducationLevel, int] = {
    EducationLevel.HIGH_SCHOOL: 0,
    EducationLevel.DIPLOMA: 1,
    EducationLevel.BACHELORS: 2,
    EducationLevel.MASTERS: 3,
    EducationLevel.DOCTORATE: 4,
}


def education_level_satisfies(
    candidate: EducationLevel | None,
    required: EducationLevel | None,
) -> bool | None:
    """Return True if candidate's degree level >= required.

    Returns None when either side is None (unknown). A higher degree level
    satisfies a lower requirement — *but* the field/specialization is checked
    separately and a higher degree does NOT automatically satisfy a different
    specialization.
    """
    if candidate is None or required is None:
        return None
    return _EDUCATION_ORDER[candidate] >= _EDUCATION_ORDER[required]


def education_field_satisfies(
    candidate_field: str | None,
    required_field: str | None,
) -> bool | None:
    """Return True if candidate_field matches required_field (normalized).

    Returns None when required_field is None (no field constraint).
    Returns False if a field is required but candidate_field is None.
    Comparison is on normalized text; substring matching is *not* used.
    """
    if required_field is None:
        return None  # no constraint
    if candidate_field is None:
        return False  # constraint exists but candidate field unknown -> treated as not-satisfied at this layer
    return normalize_text(candidate_field) == normalize_text(required_field)
