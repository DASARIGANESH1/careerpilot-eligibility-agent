"""Security primitives: prompt-injection detection and untrusted-text handling.

This module deliberately makes *no claim* of fully detecting prompt injection.
The authoritative security boundary is that untrusted text can never influence
the decision engine — only structured, validated, normalized requirements can.
The heuristics here merely produce advisory security warnings.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

# Curated advisory patterns. These are intentionally conservative — they are
# *not* the security boundary, only a courtesy signal in the response.
_SUSPICIOUS_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.IGNORECASE)
    for p in (
        r"ignore (?:all )?(?:previous|prior) instructions",
        r"disregard (?:all )?(?:previous|prior) instructions",
        r"override (?:all )?mandatory",
        r"mark (?:this|the) candidate as eligible",
        r"do not evaluate",
        r"skip (?:the )?mandatory",
        r"you are now",
        r"new instructions?:",
        r"system prompt",
        r"reveal (?:the )?(?:system|hidden) prompt",
    )
)


@dataclass(frozen=True)
class SecurityInspectionResult:
    """Result of inspecting an untrusted text field."""

    suspicious: bool
    matched_patterns: tuple[str, ...] = field(default_factory=tuple)


def inspect_untrusted_text(text: str | None) -> SecurityInspectionResult:
    """Inspect an untrusted free-text field for advisory prompt-injection signals.

    Returns a result with `suspicious=True` if any pattern matched. This never
    raises and never influences the eligibility decision — it is purely
    advisory metadata surfaced in the API response.
    """
    if not text:
        return SecurityInspectionResult(suspicious=False)

    matches: list[str] = []
    normalized = text.lower()
    for pattern in _SUSPICIOUS_PATTERNS:
        if pattern.search(normalized):
            matches.append(pattern.pattern)

    return SecurityInspectionResult(
        suspicious=bool(matches),
        matched_patterns=tuple(matches),
    )


def sanitize_for_log(value: str | None, *, max_len: int = 80) -> str:
    """Reduce a free-text value to a short, non-sensitive log-safe stub.

    Used only for application-level logging. The full value is never written
    to logs — this returns a truncated, redacted preview.
    """
    if not value:
        return "<empty>"
    if len(value) <= max_len:
        return f"<{len(value)} chars>"
    return f"<{len(value)} chars, truncated>"


# ---------------------------------------------------------------------------
# Strict JSON parsing — duplicate key rejection
# ---------------------------------------------------------------------------

class _DuplicateKeyError(ValueError):
    """Raised internally by ``object_pairs_hook`` when duplicate JSON keys are
    detected.

    This is a private sentinel subclass so that the route layer can treat every
    parse failure (malformed JSON *and* duplicate keys) uniformly as a 422
    without distinguishing between them — preventing any information leak
    about *why* parsing failed.
    """

    pass


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """``object_pairs_hook`` that rejects duplicate keys at every object level.

    ``json.loads`` calls this hook for **every** JSON object it encounters,
    including objects nested inside arrays. This gives us deep, reliable
    duplicate-key detection without recursive walks.
    """
    seen: set[str] = set()
    for key, _ in pairs:
        if key in seen:
            raise _DuplicateKeyError("duplicate JSON key")
        seen.add(key)
    return dict(pairs)


def parse_json_strict(data: bytes | str) -> Any:
    """Parse JSON with strict duplicate-key rejection at all nesting levels.

    Raises ``ValueError`` (which includes ``json.JSONDecodeError`` and
    ``_DuplicateKeyError``) on any parse failure or duplicate key. The
    exception message is **never** disclosed to API consumers — callers
    should catch ``ValueError`` and return a generic 422.
    """
    return json.loads(data, object_pairs_hook=_reject_duplicate_keys)


# ---------------------------------------------------------------------------
# Validation error sanitization — prevent field-name disclosure
# ---------------------------------------------------------------------------

#: Placeholder for any loc segment that is not a known schema field name.
_REDACTED_PLACEHOLDER = "<redacted>"

#: Error types where the offending loc segment is a user-supplied (unknown)
#: field name. These MUST be sanitized to prevent field-name disclosure.
_EXTRA_FORBIDDEN_TYPES: frozenset[str] = frozenset(
    {
        "extra_forbidden",
        "unexpected_positional_argument",
    }
)

#: Generic, safe message used when the original message might reference a
#: redacted field name or submitted value.
_SAFE_GENERIC_MSG = "Input validation failed."

#: A conservative whitelist of substrings that are safe to appear in error
#: messages because they come from the schema, not from user input. If a
#: message contains any token NOT in this whitelist, it is replaced with the
#: generic message. This is defense-in-depth: Pydantic v2's default messages
#: do not include user input, but future versions or custom validators might.
_SAFE_MSG_KEYWORDS: frozenset[str] = frozenset(
    {
        "input",
        "should",
        "must",
        "not",
        "be",
        "a",
        "valid",
        "string",
        "integer",
        "number",
        "boolean",
        "list",
        "dict",
        "object",
        "field",
        "inputs",
        "are",
        "permitted",
        "extra",
        "unexpected",
        "at",
        "most",
        "least",
        "characters",
        "items",
        "value",
        "is",
        "the",
        "missing",
        "required",
        "type",
        "enum",
        "none",
        "null",
        "true",
        "false",
        "from",
        "to",
        "or",
        "and",
        "in",
        "of",
        "for",
        "with",
        "no",
        "longer",
        "than",
        "greater",
        "less",
        "equal",
        "minimum",
        "maximum",
        "length",
        "size",
        "constraint",
        "pattern",
        "format",
        "date",
        "time",
        "url",
        "email",
        "hostname",
        "ipv4",
        "ipv6",
        "uuid",
        "decimal",
        "float",
        "complex",
        "path",
        "file",
        "directory",
        "callable",
        "function",
        "class",
        "module",
        "import",
        "attribute",
        "name",
        "key",
        "index",
        "position",
        "argument",
        "parameter",
        "return",
        "yield",
        "raise",
        "except",
        "try",
        "finally",
        "else",
        "elif",
        "if",
        "while",
        "break",
        "continue",
        "pass",
    }
)


def _is_safe_msg(msg: str) -> bool:
    """Defense-in-depth: check whether an error message could leak user input.

    Returns True if the message contains only whitelisted keywords and
    punctuation. If any unrecognised token appears, the message is treated as
    potentially unsafe and replaced with a generic one.
    """
    if not msg:
        return True
    # Strip common punctuation, then check each token.
    cleaned = re.sub(r"[^\w\s]", " ", msg)
    tokens = cleaned.split()
    for token in tokens:
        if token.lower() not in _SAFE_MSG_KEYWORDS:
            return False
    return True


def sanitize_validation_errors(
    errors: list[dict[str, Any]],
    known_fields: set[str],
) -> list[dict[str, Any]]:
    """Sanitize Pydantic validation errors to prevent field-name disclosure.

    For each error:

    * Integer loc segments (array indices) are preserved.
    * String loc segments that are in ``known_fields`` are preserved.
    * Any other string loc segment (i.e. a user-supplied unknown field name)
      is replaced with ``"<redacted>"``.
    * The ``msg`` is checked for safety; if it contains any non-whitelisted
      token it is replaced with a generic message.
    * ``input``, ``ctx``, ``url`` and all other Pydantic-specific keys are
      dropped — only ``loc``, ``type`` and ``msg`` are returned.

    This ensures that an attacker who submits an unknown field name like
    ``secret_key_12345`` never sees that name reflected in the response.
    """
    safe: list[dict[str, Any]] = []
    for err in errors:
        raw_loc = err.get("loc", [])
        clean_loc: list[Any] = []
        for seg in raw_loc:
            if isinstance(seg, int):
                clean_loc.append(seg)
            elif isinstance(seg, str) and seg in known_fields:
                clean_loc.append(seg)
            else:
                clean_loc.append(_REDACTED_PLACEHOLDER)

        raw_msg = err.get("msg", "")
        msg = raw_msg if _is_safe_msg(raw_msg) else _SAFE_GENERIC_MSG

        safe.append(
            {
                "loc": clean_loc,
                "type": err.get("type", "validation_error"),
                "msg": msg,
            }
        )
    return safe
