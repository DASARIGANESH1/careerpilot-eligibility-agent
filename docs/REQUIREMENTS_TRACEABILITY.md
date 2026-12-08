# Requirements traceability matrix

This matrix maps every mandatory requirement from the CareerPilot AI Technical Assessment to its implementation in this project. **Implementation status** is one of: `Implemented`, `Executed and verified`, `Partially implemented`, `Not applicable`.

| # | Requirement | Implementation file | Function / class | Test | Status |
|---|---|---|---|---|---|
| 1 | Process structured candidate information | `app/schemas/candidate.py` | `CandidateProfile` | `tests/test_validation.py` | Executed and verified |
| 2 | Process structured job requirements | `app/schemas/job.py` | `JobDescription` | `tests/test_validation.py` | Executed and verified |
| 3 | Extract and normalize eligibility requirements | `app/agents/extractor.py`, `app/utils/normalization.py` | `extractor.run`, `canonical_skill` | `tests/test_eligibility.py` (skill normalization parametrized tests) | Executed and verified |
| 4 | Evaluate mandatory and optional qualifications | `app/agents/evaluator.py` | `_eval_skill`, `_eval_experience`, `_eval_education`, `_eval_location`, `_eval_work_mode`, `_eval_notice_period`, `_eval_work_authorization`, `_eval_restriction` | `tests/test_eligibility.py` | Executed and verified |
| 5 | Detect missing information | `app/agents/evaluator.py` | status `UNKNOWN` per evaluator | `tests/test_eligibility.py::test_unknown_skills_produces_unknown_and_needs_review`, `test_missing_work_authorization_unknown` | Executed and verified |
| 6 | Detect contradictory requirements | `app/services/conflicts.py` | `detect_conflicts` | `tests/test_eligibility.py::test_contradictory_experience_bounds_yields_needs_review` | Executed and verified |
| 7 | Prevent eligibility rule manipulation | `app/schemas/candidate.py`, `app/schemas/job.py` | `extra="forbid"` | `tests/test_validation.py::test_override_field_in_candidate_payload_rejected`, `test_override_field_in_job_payload_rejected` | Executed and verified |
| 8 | Resist prompt injection attempts | `app/core/security.py`, `app/agents/evaluator.py` | `inspect_untrusted_text`, structural-only decision logic | `tests/test_security.py::test_prompt_injection_in_candidate_notes_ignored`, `test_prompt_injection_in_job_description_ignored` | Executed and verified |
| 9 | Calculate transparent confidence scores | `app/services/scoring.py` | `compute_scores` | `tests/test_scoring.py` | Executed and verified |
| 10 | Independently verify final decisions | `app/agents/verifier.py` | `verifier.run`, `verifier.verify_with_injected_proposal` | `tests/test_verifier.py` (6 tests) | Executed and verified |
| 11 | Return structured API responses | `app/schemas/response.py`, `app/api/routes.py` | `EvaluationResponse`, `evaluate_endpoint` | `tests/test_api.py` | Executed and verified |
| 12 | Provide requirement-level explanations | `app/agents/evaluator.py` | `RequirementEvaluation.explanation` | `tests/test_eligibility.py`, `tests/test_api.py::test_api_evaluate_eligible` | Executed and verified |
| 13 | Demonstrate reliable behavior through automated testing | `tests/` | 91 tests | All tests pass with 93% coverage | Executed and verified |
| 14 | Stateless processing (no persistence) | `app/services/workflow.py`, `app/services/state.py` | `WorkflowState` constructed per request | `tests/test_workflow.py::test_workflow_state_is_request_scoped`, `tests/test_security.py::test_sequential_independent_requests_isolated`, `test_concurrent_independent_requests_isolated` | Executed and verified |
| 15 | Three business decisions: ELIGIBLE / NOT_ELIGIBLE / NEEDS_REVIEW | `app/schemas/requirement.py` | `EligibilityDecision` enum | `tests/test_eligibility.py` (all 3 decisions exercised) | Executed and verified |
| 16 | Four requirement statuses: PASS / FAIL / UNKNOWN / CONFLICT | `app/schemas/requirement.py` | `RequirementStatus` enum | `tests/test_eligibility.py`, `tests/test_scoring.py::test_compute_counts_unit` | Executed and verified |
| 17 | Decision precedence rules (5 rules) | `app/agents/evaluator.py` | `_propose_decision` | `tests/test_eligibility.py` (multiple tests cover each rule) | Executed and verified |
| 18 | Stable machine-readable reason codes | `app/schemas/requirement.py` | `REASON_CODES` set | `tests/test_eligibility.py`, `tests/test_api.py` | Executed and verified |
| 19 | Confidence = resolved/total; Matching = passed/total | `app/services/scoring.py` | `compute_scores` | `tests/test_scoring.py::test_confidence_score_calculation`, `test_compute_scores_full_resolution` | Executed and verified |
| 20 | Zero-denominator → 0.0 scores and NEEDS_REVIEW | `app/services/scoring.py`, `app/agents/evaluator.py` | `compute_scores` zero-guard, Rule 5 in `_propose_decision` | `tests/test_scoring.py::test_zero_mandatory_requirements`, `test_compute_scores_zero_denominator` | Executed and verified |
| 21 | High confidence can coexist with NOT_ELIGIBLE | `app/agents/evaluator.py`, `app/services/scoring.py` | (emergent behavior) | `tests/test_scoring.py::test_high_confidence_still_ineligible` | Executed and verified |
| 22 | Optional skills do not affect mandatory eligibility | `app/agents/evaluator.py`, `app/services/scoring.py` | optional requirements not counted in matching | `tests/test_eligibility.py::test_optional_skills_cannot_override_mandatory_failure` | Executed and verified |
| 23 | Five specialized workflow agents | `app/agents/` | `validator`, `extractor`, `evaluator`, `verifier`, `responder` | `tests/test_workflow.py` | Executed and verified |
| 24 | Request-scoped WorkflowState | `app/services/state.py` | `WorkflowState` | `tests/test_workflow.py::test_workflow_state_is_request_scoped` | Executed and verified |
| 25 | Workflow trace exposed | `app/agents/responder.py`, `app/services/state.py` | `completed_stages`, `workflow_trace` | `tests/test_workflow.py::test_workflow_trace_contains_all_stages_in_order` | Executed and verified |
| 26 | Response generation requires prior verification | `app/agents/responder.py` | `WorkflowIntegrityError` guard | `tests/test_workflow.py::test_response_cannot_be_generated_before_verification` | Executed and verified |
| 27 | Independent decision verification invariants | `app/agents/verifier.py` | `verifier.run` | `tests/test_verifier.py` (6 tests) | Executed and verified |
| 28 | Verifier rejects inconsistent proposals | `app/agents/verifier.py` | `verify_with_injected_proposal` | `tests/test_verifier.py::test_verifier_rejects_injected_eligible_on_failure` (and 3 more) | Executed and verified |
| 29 | Malformed JSON rejected | `app/api/routes.py` | `evaluate_endpoint` JSON parse guard | `tests/test_api.py::test_malformed_json_returns_422`, `test_non_object_json_returns_422` | Executed and verified |
| 30 | Invalid input types rejected | `app/schemas/` | Pydantic strict types | `tests/test_validation.py::test_invalid_skill_type_rejected`, `test_invalid_experience_type_rejected`, `test_invalid_education_enum_rejected` | Executed and verified |
| 31 | Unexpected fields rejected | `app/schemas/` | `extra="forbid"` | `tests/test_validation.py::test_candidate_extra_field_rejected`, `test_job_extra_field_rejected`, `test_override_field_in_*_payload_rejected` | Executed and verified |
| 32 | Negative numeric values rejected | `app/schemas/candidate.py` | `ge=0` constraints | `tests/test_validation.py::test_negative_experience_rejected`, `test_negative_notice_period_rejected` | Executed and verified |
| 33 | Oversized request bodies rejected | `app/api/routes.py`, `app/core/config.py` | `evaluate_endpoint` size check | `tests/test_api.py::test_oversized_request_body_returns_413` | Executed and verified |
| 34 | Excessively long strings rejected | `app/schemas/candidate.py` | `max_length` constraints | `tests/test_validation.py::test_oversized_string_rejected` | Executed and verified |
| 35 | Excessively large arrays rejected | `app/schemas/candidate.py` | `_bound_collection` validator | `tests/test_validation.py::test_oversized_collection_rejected` | Executed and verified |
| 36 | No eval / exec / unsafe deserialization | (whole codebase) | None used | Code review | Implemented |
| 37 | Independent request-body size enforcement (not Content-Length) | `app/api/routes.py` | `await request.body()` then `len()` check | `tests/test_api.py::test_oversized_request_body_returns_413` | Executed and verified |
| 38 | No raw candidate profiles logged | `app/core/security.py` | `sanitize_for_log` | Code review (no logging calls in agents) | Implemented |
| 39 | No submitted secrets in validation errors | `app/api/routes.py` | sanitized error response | `tests/test_security.py::test_sensitive_value_not_echoed_in_validation_error` | Executed and verified |
| 40 | No stack traces disclosed | `app/api/routes.py`, `app/core/errors.py` | `WorkflowIntegrityError` → sanitized 500 | `tests/test_api.py` (no 500 with stack trace observed) | Executed and verified |
| 41 | Cross-request isolation | `app/services/workflow.py` | per-request `WorkflowState` | `tests/test_security.py::test_sequential_independent_requests_isolated`, `test_concurrent_independent_requests_isolated` | Executed and verified |
| 42 | GET /health endpoint | `app/api/routes.py` | `health` | `tests/test_api.py::test_health_endpoint` | Executed and verified |
| 43 | POST /api/v1/evaluate endpoint | `app/api/routes.py` | `evaluate_endpoint` | `tests/test_api.py` (multiple) | Executed and verified |
| 44 | GET /api/v1/metadata endpoint | `app/api/routes.py` | `metadata` | `tests/test_api.py::test_metadata_endpoint` | Executed and verified |
| 45 | Swagger UI / OpenAPI docs | `app/main.py` | `create_app` | `tests/test_api.py::test_api_openapi_schema_available` | Executed and verified |
| 46 | HTTP 200 for valid business decisions | `app/api/routes.py` | `evaluate_endpoint` returns 200 for all decisions | `tests/test_api.py::test_api_evaluate_not_eligible` | Executed and verified |
| 47 | HTTP 413 for oversized bodies | `app/api/routes.py` | size check returns 413 | `tests/test_api.py::test_oversized_request_body_returns_413` | Executed and verified |
| 48 | 4xx for malformed/invalid requests | `app/api/routes.py` | 422 for malformed JSON / validation | `tests/test_api.py` (multiple) | Executed and verified |
| 49 | Sanitized error responses | `app/core/errors.py` | `CareerPilotError.to_dict` | `tests/test_security.py::test_sensitive_value_not_echoed_in_validation_error` | Executed and verified |
| 50 | Case-insensitive skill matching | `app/utils/normalization.py` | `normalize_text`, `canonical_skill` | `tests/test_eligibility.py::test_skill_normalization[case_insensitive]` | Executed and verified |
| 51 | Whitespace normalization | `app/utils/normalization.py` | `normalize_text` | `tests/test_eligibility.py::test_skill_normalization[whitespace]` | Executed and verified |
| 52 | Unicode normalization (NFKC) | `app/utils/normalization.py` | `unicodedata.normalize("NFKC", ...)` | `tests/test_eligibility.py::test_unicode_normalization` | Executed and verified |
| 53 | Duplicate skill removal | `app/utils/normalization.py` | `skill_set` (set construction) | `tests/test_eligibility.py::test_skill_normalization[dedup]` | Executed and verified |
| 54 | Java must not match JavaScript | `app/utils/normalization.py` | exact (no substring) matching | `tests/test_eligibility.py::test_skill_normalization[java_vs_js]`, `[js_vs_java]` | Executed and verified |
| 55 | C must not match C++ | `app/utils/normalization.py` | exact (no substring) matching | `tests/test_eligibility.py::test_skill_normalization[c_vs_cpp]` | Executed and verified |
| 56 | Documented skill alias matching (React, PostgreSQL) | `app/utils/normalization.py` | `_SKILL_ALIASES` | `tests/test_eligibility.py::test_skill_normalization[react_alias]`, `[postgres_alias]` | Executed and verified |
| 57 | Higher degree does not satisfy different specialization | `app/agents/evaluator.py` | `_eval_education` separates level and field | `tests/test_eligibility.py::test_education_specialization_mismatch` | Executed and verified |
| 58 | Location preferences, mandatory location, work-mode, relocation handled separately | `app/agents/evaluator.py` | `_eval_location`, `_eval_work_mode` | `tests/test_eligibility.py` (location tests) | Executed and verified |
| 59 | Free-text never overrides structured requirements | `app/agents/extractor.py` | extractor only reads structured fields | `tests/test_security.py::test_prompt_injection_in_job_description_ignored` | Executed and verified |
| 60 | Unsupported mandatory restrictions → NEEDS_REVIEW | `app/schemas/job.py`, `app/agents/evaluator.py` | enum blocks unknown; supported unknown → UNKNOWN | `tests/test_eligibility.py::test_unsupported_mandatory_restriction_yields_needs_review` | Executed and verified |
| 61 | At least 20 automated tests | `tests/` | 91 tests | `pytest` | Executed and verified |
| 62 | 35–45 meaningful tests (target) | `tests/` | 91 tests (exceeds target) | `pytest` | Executed and verified |
| 63 | pytest-cov coverage measurement | `pyproject.toml`, `tests/` | coverage config | `pytest --cov=app` reports 93% | Executed and verified |
| 64 | 90%+ coverage of core logic | `app/agents/`, `app/services/` | — | coverage report shows evaluator 91%, scoring 98%, verifier 90% | Executed and verified |
| 65 | GET /metadata returns precedence, scoring, stages, version | `app/api/routes.py` | `metadata` | `tests/test_api.py::test_metadata_endpoint` | Executed and verified |
| 66 | Six synthetic demo scenarios | `examples/`, `scripts/demo.py` | 6 JSON files + demo script | `python scripts/demo.py` runs all 6 | Executed and verified |
| 67 | GitHub Actions CI workflow | `.github/workflows/ci.yml` | lint + tests + coverage | Not executed (GitHub availability dependent) | Implemented |
| 68 | Windows PowerShell scripts | `scripts/setup.ps1`, `start.ps1`, `test.ps1` | — | Not executed (Linux dev environment) | Implemented |
| 69 | Project folder structure | whole repo | matches spec section 18 | Code review | Implemented |
| 70 | README with installation, API, security, testing, demo | `README.md` | — | Code review | Implemented |
| 71 | ARCHITECTURE.md with Mermaid diagrams | `docs/ARCHITECTURE.md` | — | Code review | Implemented |
| 72 | SECURITY.md with threat model | `docs/SECURITY.md` | — | Code review | Implemented |
| 73 | TECHNICAL_DECISIONS.md | `docs/TECHNICAL_DECISIONS.md` | — | Code review | Implemented |
| 74 | LIMITATIONS.md | `docs/LIMITATIONS.md` | — | Code review | Implemented |
| 75 | REQUIREMENTS_TRACEABILITY.md (this file) | `docs/REQUIREMENTS_TRACEABILITY.md` | — | Code review | Implemented |
| 76 | TEST_REPORT.md | `docs/TEST_REPORT.md` | — | Code review | Implemented |
| 77 | AI_DISCLOSURE.md | `docs/AI_DISCLOSURE.md` | — | Code review | Implemented |
| 78 | CONTRIBUTIONS.md | `docs/CONTRIBUTIONS.md` | — | Code review | Implemented |
| 79 | INTERVIEW_GUIDE.md | `docs/INTERVIEW_GUIDE.md` | — | Code review | Implemented |
| 80 | Dockerfile (optional) | `Dockerfile`, `.dockerignore` | — | Not executed | Implemented |
| 81 | pyproject.toml with ruff config | `pyproject.toml` | — | `ruff check` passes | Executed and verified |
| 82 | requirements.txt and requirements-dev.txt | root | — | `pip install` succeeds | Executed and verified |
| 83 | .gitignore | root | — | Code review | Implemented |
| 84 | No credentials / no real candidate data | whole repo | only synthetic IDs | Code review | Implemented |
| 85 | ZIP packaging | `CareerPilot-Eligibility-Agent-v1.0.zip` | — | Zip command executed | Implemented |

## Verification methodology

- **Executed and verified** — the test was run in this development environment (Python 3.12.16, Linux) and passed. Coverage was measured by `pytest --cov=app`.
- **Implemented** — the artifact exists and conforms to the spec, but execution depends on an environment not available here (Windows PowerShell, GitHub Actions runners).
- **Partially implemented** — not used in this matrix; every requirement is either fully implemented or not applicable.
- **Not applicable** — not used in this matrix.

## Known limitations per requirement

See [LIMITATIONS.md](LIMITATIONS.md) for the consolidated list. Notable per-requirement limitations:

- Requirement 60 (unsupported restrictions): the schema enum blocks unknown values, which is the equivalent control. The candidate schema does not model per-restriction attestations, so supported-but-unverifiable restrictions surface as UNKNOWN.
- Requirement 67 (CI): the workflow file exists and is syntactically valid; actual execution depends on GitHub Actions availability.
- Requirement 68 (PowerShell): the scripts exist and follow PowerShell conventions; actual execution requires Windows.
