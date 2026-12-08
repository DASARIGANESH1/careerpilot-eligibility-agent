# Limitations

This document is intentionally candid about what the system does **not** do. The application is an evaluation prototype using synthetic data; it is not intended to make real employment decisions.

## 1. Structured input requirement

The system only accepts structured JSON inputs conforming to `CandidateProfile` and `JobDescription`. It does **not** parse natural-language resumes or job postings. Free-text `description_text` is advisory only and never used to derive requirements.

## 2. Limited skill alias mapping

The skill alias map in `app/utils/normalization.py` is deliberately tiny and reviewable. It covers ~25 common aliases (React/React.js, PostgreSQL/Postgres, Node.js/NodeJS, etc.). It is **not** a universal skills ontology. Skills outside the map are compared by exact normalized string equality.

## 3. Limited employment restriction vocabulary

The `EmploymentRestriction` enum covers five synthetic restrictions (`DRIVERS_LICENSE`, `SHIFT_WORK`, `ON_CALL`, `TRAVEL_REQUIRED`, `BACKGROUND_CHECK`). The candidate schema does not model per-restriction attestations, so every mandatory restriction surfaces as `UNKNOWN` → `NEEDS_REVIEW`. Unsupported restrictions outside the enum are rejected by Pydantic at the schema layer (equivalent to `UNSUPPORTED_RESTRICTION`).

## 4. No external verification of candidate claims

The system trusts the structured candidate profile. It does **not**:

- Verify employment history with former employers.
- Verify education with issuing institutions.
- Run background checks.
- Validate work authorization with immigration authorities.
- Cross-reference skills with certifications.

## 5. No legal verification of work authorization

`WorkAuthorization` is a synthetic vocabulary (`AUTHORIZED`, `NOT_AUTHORIZED`, `REQUIRES_SPONSORSHIP`). It is **not** a legal determination. Real work-authorization status depends on jurisdiction, visa type, and employer-specific sponsorship policy.

## 6. No real-world hiring prediction

The system evaluates **structural eligibility** against **declared** requirements. It does **not** predict:

- Job performance.
- Cultural fit.
- Long-term retention.
- Likelihood of accepting an offer.

## 7. No statistically calibrated confidence score

`confidence_score` is an information-completeness indicator: the fraction of applicable mandatory requirements that have been resolved (`PASS` or `FAIL`). It is **not** a probability that the candidate will be hired or will succeed. A candidate can have `confidence_score = 1.0` and still be `NOT_ELIGIBLE`.

## 8. Limited natural-language interpretation

The system does not interpret free-text. The `description_text` field is advisory only. If a recruiter writes "we really want someone who knows Kubernetes" in `description_text` but forgets to add `Kubernetes` to `mandatory_skills`, the system will **not** infer the requirement. This is by design — inferred requirements would be non-deterministic and non-auditable.

## 9. Prototype-level deployment limitations

- No authentication.
- No rate limiting.
- No TLS.
- No audit log.
- No horizontal-scaling configuration.
- No production-grade monitoring.
- No formal verification.
- No penetration testing.
- No compliance certification.

## 10. No claim of production-grade security

The security controls are appropriate for a developer-laptop evaluation. They demonstrate **principles** (input validation, output sanitization, stateless isolation, architectural prompt-injection resistance) but are **not** a substitute for a production security review. See [SECURITY.md](SECURITY.md) for the full residual-risk list.

## 11. No guarantee of detecting every adversarial text pattern

The advisory prompt-injection detector uses a conservative curated pattern list. Sophisticated or novel injections may not trigger a warning. This is acceptable because detection is **not** the security boundary — the boundary is architectural (untrusted text cannot influence the decision).

## 12. No guarantee of fair or legally compliant real-world hiring decisions

The eligibility rules are synthetic. Real hiring decisions must comply with:

- Local labor laws.
- Anti-discrimination statutes.
- Data-protection regulations (GDPR, CCPA, DPDP, etc.).
- Industry-specific regulations.

Using this system for real hiring would require a legal review of every rule, the data collected, and the decision logic. The system is **not** designed for that purpose.

## 13. Architectural assumption: FAIL + UNKNOWN → NOT_ELIGIBLE

When a mandatory `FAIL` and a mandatory `UNKNOWN` coexist (no contradiction), the system returns `NOT_ELIGIBLE`. This is a documented choice: a definitive negative is more informative than an unresolved unknown. A future iteration could expose this as a configurable policy.

## 14. Restriction handling simplification

Because the candidate schema does not model per-restriction attestations, every mandatory `EmploymentRestriction` surfaces as `UNKNOWN`. A future iteration could add a `candidate_attestations: dict[EmploymentRestriction, bool]` field to enable real evaluation.

## 15. Education field comparison is exact

`education_field_satisfies` compares normalized strings exactly. "Computer Science" matches "computer science" but does **not** match "Computer Engineering" or "CS". A future iteration could add a field-alias map (similar to the skill alias map).

## 16. Location comparison is exact

`normalize_location` compares normalized strings. "Bengaluru" and "Bangalore" are distinct tokens. The system does not perform geographic reasoning. A future iteration could integrate with a geocoding service (with appropriate privacy review).
