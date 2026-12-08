# Architecture

This document describes the architecture of the CareerPilot Intelligent Job Eligibility Agent: components, request lifecycle, workflow state, data flow, decision verification, and decision precedence.

## 1. High-level architecture

```mermaid
flowchart TD
    A[Candidate Profile + Job Description] --> B[FastAPI REST API]
    B --> C[Input Validation Agent]
    C --> D[Conflict Detection]
    D --> E[Requirement Extraction Agent]
    E --> F[Eligibility Evaluation Agent]
    F --> G[Confidence + Matching Scoring]
    G --> H[Decision Verification Agent]
    H --> I[Response Generation Agent]
    I --> J[Explainable Structured JSON]
```

The system is **stateless**. No candidate profile or job description is persisted. Each request constructs a fresh `WorkflowState`, mutates it stage-by-stage, and discards it.

## 2. Workflow sequence

```mermaid
sequenceDiagram
    participant Client
    participant API as FastAPI
    participant WF as Workflow Orchestrator
    participant V as Validator
    participant CD as Conflict Detector
    participant EX as Extractor
    participant EV as Evaluator
    participant SC as Scoring
    participant VR as Verifier
    participant RS as Responder

    Client->>API: POST /api/v1/evaluate
    API->>API: Size check + JSON parse + Pydantic validation
    API->>WF: evaluate(candidate, job)
    WF->>V: run(state)
    V-->>WF: state (security warnings)
    WF->>CD: detect_conflicts(job)
    CD-->>WF: conflicts[]
    WF->>EX: run(state)
    EX-->>WF: state (normalized_requirements[])
    WF->>EV: run(state)
    EV-->>WF: state (evaluations[], proposed_decision)
    WF->>SC: compute_counts + compute_scores
    SC-->>WF: counts, confidence, matching
    WF->>VR: run(state)
    VR-->>WF: state (verified_decision, decision_verified)
    WF->>RS: run(state)
    RS-->>WF: EvaluationResponse
    WF-->>API: EvaluationResponse
    API-->>Client: 200 OK + JSON
```

## 3. Component responsibilities

### `app/api/routes.py`
FastAPI router. Three endpoints: `/health`, `/api/v1/metadata`, `/api/v1/evaluate`. The evaluate endpoint performs independent request-body size enforcement, safe JSON parsing, top-level field rejection, and Pydantic schema validation before handing off to the workflow.

### `app/core/config.py`
Immutable `Settings` (Pydantic `BaseModel`). Holds size limits, string/collection bounds, version, host, port. No secrets.

### `app/core/errors.py`
Sanitized error hierarchy. `CareerPilotError` is the base; subclasses carry a generic `public_message` and an `http_status`. Stack traces and raw input values are never disclosed.

### `app/core/security.py`
Advisory prompt-injection pattern matching. **Not the security boundary.** The security boundary is that untrusted free-text never reaches the decision engine — only structured, validated, normalized requirements do.

### `app/schemas/`
Pydantic v2 models for `CandidateProfile`, `JobDescription`, `NormalizedRequirement`, `RequirementEvaluation`, `EvaluationResponse`, `RequirementCounts`. All use `extra="forbid"`.

### `app/utils/normalization.py`
The most security-sensitive module. Skill normalization uses **explicit alias mapping** and exact (normalized) comparison. Substring matching is forbidden: `Java` does not match `JavaScript`, `C` does not match `C++`. Documented aliases (e.g., `React.js` → `react`, `Postgres` → `postgresql`) are reviewable additions.

### `app/agents/validator.py`
Stage 1. Validates that candidate and job are set; runs advisory security inspection on untrusted free-text fields; records warnings. Marks `INPUT_VALIDATED`.

### `app/agents/extractor.py`
Stage 2. Converts the structured `JobDescription` into a flat list of `NormalizedRequirement` objects. Each requirement gets a stable ID (e.g., `skill.mandatory.0`, `experience.minimum`, `education.level`), a category, a mandatory flag, an expected dict, and a comparison operator. Free-text `description_text` is **never** used to derive requirements.

### `app/agents/evaluator.py`
Stage 3. Evaluates each `NormalizedRequirement` against the candidate. Dispatches by category to one of eight private evaluators (`_eval_skill`, `_eval_experience`, `_eval_education`, `_eval_location`, `_eval_work_mode`, `_eval_notice_period`, `_eval_work_authorization`, `_eval_restriction`). Each returns a `RequirementEvaluation` with status `PASS` / `FAIL` / `UNKNOWN` / `CONFLICT` and a stable reason code. The evaluator then proposes a decision by applying the five precedence rules. Marks `ELIGIBILITY_EVALUATED`.

### `app/agents/verifier.py`
Stage 4. **Independently re-derives** the correct decision purely from `state.evaluations` and `state.conflicts` — it does **not** trust the evaluator's proposal. If the proposal disagrees with the derivation, the verifier substitutes the safe derived decision and marks `decision_verified = False`. Marks `DECISION_VERIFIED`.

### `app/agents/responder.py`
Stage 5. Materializes the final `EvaluationResponse`. Enforces the workflow invariant: response cannot be generated before `DECISION_VERIFIED`. Aggregates supporting reasons, missing qualifications, unresolved information. Marks `RESPONSE_GENERATED`.

### `app/services/state.py`
`WorkflowState` dataclass. Request-scoped. Holds inputs, normalized requirements, evaluations, conflicts, security warnings, scores, counts, proposed decision, verified decision, completed stages, evaluation id. Never shared across requests.

### `app/services/scoring.py`
`compute_counts` walks evaluations and produces the six integer counts. `compute_scores` applies the documented formulas with rounding and zero-denominator handling.

### `app/services/conflicts.py`
`detect_conflicts` checks for material contradictions in the job (currently: `min_experience_months > max_experience_months`). The result short-circuits the decision to `NEEDS_REVIEW` (Rule 1).

### `app/services/workflow.py`
The orchestrator. Constructs the `WorkflowState`, runs the five agents in order, computes scores between evaluation and verification, and returns the response. Sequential, deterministic, no async orchestration.

## 4. Request lifecycle

1. Client sends `POST /api/v1/evaluate` with `{candidate, job}`.
2. FastAPI route reads the raw body and enforces the size limit independently.
3. JSON is parsed safely; non-object payloads are rejected with 422.
4. Top-level keys are validated — only `candidate` and `job` are permitted (no override fields).
5. Pydantic validates both objects. Validation errors are sanitized (no input values echoed).
6. The workflow orchestrator runs the five stages in order.
7. Scoring is computed after evaluation and before verification.
8. The verifier independently re-derives the decision and either accepts the proposal or substitutes a safe fallback.
9. The responder materializes the response (raising `WorkflowIntegrityError` if verification was skipped).
10. The route returns HTTP 200 with the structured response for any business decision.

## 5. Workflow state

`WorkflowState` is a mutable dataclass carried through the workflow. Its lifecycle:

- Constructed by the orchestrator with `candidate`, `job`, `evaluation_id`.
- Mutated stage-by-stage: each agent adds its outputs.
- Never persisted.
- Never shared across requests.
- Discarded after the response is returned.

There is **no global mutable state** anywhere in the application. Every test that runs `evaluate()` twice gets two independent states.

## 6. Data flow

```
candidate ──┐
            ├─> validator ─> extractor ─> evaluator ─> scoring ─> verifier ─> responder
job ────────┘                    │            │                       │
                                 │            │                       │
                                 v            v                       v
                          normalized_     evaluations           EvaluationResponse
                          requirements    + proposed_decision
```

## 7. Decision verification

The verifier enforces these invariants:

- `ELIGIBLE` cannot contain failed mandatory requirements.
- `ELIGIBLE` cannot contain unresolved (UNKNOWN) mandatory requirements.
- `ELIGIBLE` cannot contain contradictory (CONFLICT) mandatory requirements.
- `NOT_ELIGIBLE` requires at least one mandatory FAIL (and no material conflict).
- `NEEDS_REVIEW` is always safe — the verifier may downgrade to it.
- High matching score cannot override a mandatory failure.
- Optional skills cannot override mandatory restrictions.
- Empty mandatory requirements → `NEEDS_REVIEW` (never `ELIGIBLE`).
- User-provided instructions cannot modify decision rules.

If the evaluator's proposal is inconsistent, the verifier substitutes the safe derived decision and marks `decision_verified = False`. The substituted decision is always the independently-derived one.

## 8. Decision precedence

| # | Rule | Result |
|---|---|---|
| 1 | Material contradiction in mandatory requirements | `NEEDS_REVIEW` |
| 2 | Any definitive mandatory `FAIL` (no contradiction) | `NOT_ELIGIBLE` |
| 3 | Unresolved mandatory `UNKNOWN` (no failures) | `NEEDS_REVIEW` |
| 4 | All mandatory requirements satisfied | `ELIGIBLE` |
| 5 | No meaningful mandatory requirements | `NEEDS_REVIEW` |

**Architectural assumption (documented):** when a mandatory `FAIL` and a mandatory `UNKNOWN` coexist (no contradiction), the decision is `NOT_ELIGIBLE`. A definitive negative is more informative than an unresolved unknown.

## 9. Why this is a "deterministic agentic-style workflow" (not an autonomous LLM system)

The five components are called "agents" in the spec's vocabulary, but they are:

- **Deterministic** — given the same inputs, they always produce the same outputs.
- **Sequential** — there is no autonomous orchestration, no tool use, no LLM in the loop.
- **Stateless across requests** — each request gets a fresh `WorkflowState`.
- **Independently verifiable** — the verifier re-derives the decision rather than trusting the evaluator.
- **Explainable** — every requirement produces a structured `RequirementEvaluation` with a stable reason code.

This is deliberately simpler and more reliable than an autonomous multi-agent LLM system. It maximizes correctness, privacy, and zero-cost execution while preserving the agentic-style decomposition that makes the system understandable in an interview.
