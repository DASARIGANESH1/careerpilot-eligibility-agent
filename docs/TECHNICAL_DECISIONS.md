# Technical decisions

This document explains the major architectural choices and their trade-offs.

## 1. Why FastAPI?

FastAPI provides:

- Native async support (used here for the body-read path).
- Automatic OpenAPI 3 schema generation with Swagger UI and ReDoc.
- First-class Pydantic v2 integration for request validation.
- A clean dependency-injection and routing model.
- Excellent testability via `TestClient`.

Alternatives considered: Flask (no native async, weaker OpenAPI), Django (too heavy for a stateless microservice), Litestar (less mature ecosystem). FastAPI is the right size for this assessment.

## 2. Why Pydantic v2?

Pydantic v2 provides:

- Rust-backed validation performance.
- `extra="forbid"` for strict schema enforcement (critical for security).
- First-class enum, optional, and union support.
- `model_validator` and `field_validator` for custom rules.
- JSON Schema generation consumed by OpenAPI.

The strictness of `extra="forbid"` is the foundation of the system's resistance to schema-injection attacks.

## 3. Why deterministic rules (not an LLM)?

The assessment explicitly permits an external LLM as optional. We chose deterministic rules because:

- **Correctness** — every decision is reproducible byte-for-byte from the same inputs.
- **Privacy** — no candidate data leaves the process.
- **Zero cost** — no API keys, no per-request billing.
- **Explainability** — every requirement produces a stable reason code, not a free-text rationalization.
- **Security** — no LLM means no prompt injection can influence the decision logic.
- **Reliability** — no network, no rate limits, no model drift.
- **Auditability** — the verifier can independently re-derive the decision.

The trade-off is **limited natural-language interpretation**. Free-text `description_text` is never used to derive requirements. This is a documented limitation, not a defect.

## 4. Why no external LLM?

See (3). The assessment permits but does not require an LLM. Adding one would introduce:

- A network dependency.
- A paid API key.
- Privacy risk (candidate data sent to a third party).
- Prompt-injection risk (the LLM could be socially engineered).
- Non-determinism (the same input could produce different outputs).

None of these trade-offs are worth it for the eligibility decision itself. An LLM would be appropriate for a *separate* feature (e.g., parsing a natural-language job posting into structured fields), but that is out of scope for this assessment.

## 5. Why no database?

The application is **stateless**. There is nothing to persist:

- No user accounts.
- No historical decisions.
- No candidate profiles retained.
- No job descriptions retained.

Adding a database would introduce:

- A persistence-layer attack surface (SQL injection, connection-pool exhaustion).
- Operational complexity (backups, migrations).
- Privacy risk (retained PII).

If a future requirement asked for an audit log, a write-only append log (not a queryable database) would be the appropriate choice.

## 6. Why stateless processing?

Statelessness guarantees:

- **No cross-request data leakage** by construction.
- **Horizontal scalability** (any instance can serve any request).
- **Simpler testing** (no setup/teardown of shared state).
- **Simpler reasoning** (each request is self-contained).

The cost is that the client must resend the full candidate + job on every request. For an assessment, this is acceptable.

## 7. Why explicit workflow state?

The `WorkflowState` dataclass makes the workflow's progression explicit and inspectable:

- Each stage mutates a clearly-named field.
- The `completed_stages` list serves as a tamper-evident trace.
- The responder can enforce the invariant that response generation requires prior verification.
- Tests can construct partial states to exercise individual agents.

A more "magic" approach (e.g., implicit context variables, async event buses) would be harder to test, harder to explain in an interview, and harder to verify.

## 8. Why independent decision verification?

The verifier is the system's safety net. Even if the evaluator has a bug (e.g., proposes `ELIGIBLE` when a mandatory requirement failed), the verifier catches it:

- The verifier re-derives the correct decision purely from `state.evaluations` and `state.conflicts`.
- It does **not** trust the evaluator's proposal.
- If the proposal disagrees, it substitutes the safe derived decision and marks `decision_verified = False`.

This is the difference between "the evaluator happens to be correct" and "the system enforces correctness."

## 9. Why no separate frontend?

The assessment explicitly says a frontend is optional and should not delay the core. The Swagger UI at `/docs` is sufficient for live demonstration. A separate frontend would:

- Add a build pipeline.
- Add a JavaScript dependency tree.
- Add a CORS configuration.
- Add no value to the eligibility decision itself.

If a frontend were required later, it would be a thin React/Vue single-page app that calls `/api/v1/evaluate` — but it is not needed for this assessment.

## 10. Architectural trade-offs

| Decision | Benefit | Cost |
|---|---|---|
| Deterministic rules | Reproducible, auditable, secure | No NL interpretation |
| No database | No persistence attack surface, simpler ops | No audit log |
| Stateless | No cross-request leakage, horizontally scalable | Client resends full payload |
| Explicit workflow state | Testable, inspectable, verifiable | More boilerplate |
| Independent verifier | Catches evaluator bugs | Slight duplication of precedence logic |
| Strict Pydantic schemas | Strong input validation | More verbose models |
| Advisory (not blocking) injection detection | Never rejects legitimate candidates | Does not catch all injections |

## 11. Future production improvements

- **Authentication and authorization** — OAuth 2 / OIDC with scoped tokens.
- **Rate limiting** — token-bucket at the reverse proxy.
- **TLS termination** — at the load balancer.
- **Audit log** — append-only, write-only, with redaction.
- **Observability** — OpenTelemetry traces and metrics.
- **Formal verification** — model-checking the verifier's invariants.
- **Internationalization** — locale-aware skill aliases and location normalization.
- **Persistent skill ontology** — a maintained, versioned skills graph instead of a hardcoded alias map.
- **Compliance review** — for use in real hiring, legal review of the eligibility rules.
