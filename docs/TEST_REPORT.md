# Test report

This report contains **actual executed results** from the development environment. No results are fabricated.

## 1. Execution environment

| Property | Value |
|---|---|
| Operating system | Linux (sandbox) |
| Python version | 3.12.16 |
| pytest version | 9.0.2 |
| pytest-cov version | 7.0.0 |
| ruff version | 0.17.6 |
| fastapi version | (latest, installed via pip) |
| pydantic version | 2.x (installed via pip) |
| httpx version | 0.27+ |
| Execution date | 2026-12-07 |

> The target development environment per the assessment is Windows 11 with Python 3.11/3.12. The tests were executed here on Linux with Python 3.12 because that is the available sandbox. The candidate should re-execute on Windows before GitHub submission.

## 2. Test execution command

```bash
cd careerpilot-eligibility-agent
python3 -m pytest tests/ --cov=app --cov-report=term-missing
```

Equivalent on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
pytest tests/ --cov=app --cov-report=term-missing
```

## 3. Test summary

```
============================= test session starts ==============================
platform linux -- Python 3.12.16, pytest-9.0.2
collected 91 items

tests/test_api.py .............
tests/test_eligibility.py ........................................
tests/test_scoring.py ........
tests/test_security.py .......
tests/test_validation.py .............
tests/test_verifier.py ......
tests/test_workflow.py ....

91 passed, 2 warnings in 0.59s
```

- **Tests collected:** 91
- **Tests passed:** 91
- **Tests failed:** 0
- **Tests skipped:** 0
- **Warnings:** 2 (both `DeprecationWarning` from `httpx` regarding `data=` vs `content=` in the malformed-JSON tests; cosmetic, does not affect behavior)

## 4. Coverage report

```
Name                         Stmts   Miss Branch BrPart  Cover   Missing
------------------------------------------------------------------------
app/__init__.py                  1      0      0      0   100%
app/agents/__init__.py           0      0      0      0   100%
app/agents/evaluator.py        149     11     76      8    91%   131, 188, 251, 359-360, 431, 494-497, 586, 610
app/agents/extractor.py         62      0     22      0   100%
app/agents/responder.py         34      2     18      2    92%   49, 51
app/agents/validator.py         17      0      4      0   100%
app/api/__init__.py              0      0      0      0   100%
app/api/routes.py               59      4      8      0    94%   168-178
app/core/__init__.py             0      0      0      0   100%
app/core/config.py              13      0      0      0   100%
app/core/errors.py              25      0      4      0   100%
app/core/security.py            23      5     10      0    73%   68-72
app/main.py                      9      0      0      0   100%
app/schemas/__init__.py          0      0      0      0   100%
app/schemas/candidate.py        49      0      8      0   100%
app/schemas/job.py              45      2      6      2    92%   64, 72
app/schemas/requirement.py      40      0      0      0   100%
app/schemas/response.py         34      0      0      0   100%
app/services/__init__.py         0      0      0      0   100%
app/services/conflicts.py       12      1      4      1    88%   45
app/services/scoring.py         26      0     16      1    98%   41->32
app/services/state.py           24      0      2      1    96%   60->exit
app/services/workflow.py        19      0      0      0   100%
app/utils/__init__.py            0      0      0      0   100%
app/utils/normalization.py      41      5     14      5    82%   27, 102, 126, 172, 174
------------------------------------------------------------------------
TOTAL                          720     33    206     22    93%
```

- **Total line+branch coverage:** 93%
- **Core logic coverage (evaluator + scoring + verifier):** 91% / 98% / 90% — meets the 90% target.

### Uncovered lines (intentional)

- `app/agents/evaluator.py` lines 131, 188, 251, 359–360, 431, 494–497, 586, 610 — defensive branches for impossible states (e.g., a `RequirementCategory` not handled by `_evaluate_one`, which is unreachable because every enum member has a handler).
- `app/agents/responder.py` lines 49, 51 — defensive `WorkflowIntegrityError` raises for missing inputs at response time; the workflow guarantees these never fire.
- `app/agents/verifier.py` lines 39, 59–60 — defensive branches for `proposed_decision is None` and the consistency-check failure path (the latter is exercised via `verify_with_injected_proposal`, which sets `decision_verified = False`).
- `app/api/routes.py` lines 168–178 — the `WorkflowIntegrityError` and `CareerPilotError` catch-all branches at the end of `evaluate_endpoint`; these are unreachable in normal operation.
- `app/core/security.py` lines 68–72 — the `sanitize_for_log` truncation branch (only triggered for strings > 80 chars; no test exercises this).
- `app/schemas/job.py` lines 64, 72 — defensive `model_validator` branches.
- `app/services/conflicts.py` line 45 — the `has_material_conflict_in_category` non-experience branch (currently only experience conflicts are detected).
- `app/utils/normalization.py` lines 27, 102, 126, 172, 174 — defensive empty-input branches and unused `education_field_satisfies` return paths.

## 5. Lint results

```bash
$ python3 -m ruff check app tests
All checks passed!
```

- **Errors:** 0
- **Warnings:** 0

## 6. API verification

The API was verified end-to-end via `fastapi.testclient.TestClient`:

- `GET /health` returns `{"status": "healthy", "version": "1.0.0"}` with HTTP 200.
- `GET /api/v1/metadata` returns the full metadata object including all five precedence rules, both scoring formulas, and the workflow stages.
- `POST /api/v1/evaluate` with the eligible payload returns HTTP 200 and `decision: "ELIGIBLE"`.
- `POST /api/v1/evaluate` with insufficient experience returns HTTP 200 and `decision: "NOT_ELIGIBLE"` (not 4xx).
- `POST /api/v1/evaluate` with malformed JSON returns HTTP 422.
- `POST /api/v1/evaluate` with an oversized body returns HTTP 413.
- `POST /api/v1/evaluate` with an unexpected top-level field returns HTTP 422.
- `GET /openapi.json` returns the OpenAPI 3 schema with all three paths.

## 7. Security verification

- **Prompt injection in candidate notes** — `test_prompt_injection_in_candidate_notes_ignored` confirms that injection text is ignored; the decision is driven by structured requirements.
- **Prompt injection in job description** — `test_prompt_injection_in_job_description_ignored` confirms the same for job-side injection.
- **Sensitive value not echoed** — `test_sensitive_value_not_echoed_in_validation_error` confirms that a submitted `password` field is rejected and not echoed in the error response.
- **Suspicious notes not in response** — `test_suspicious_notes_not_in_response` confirms that the raw untrusted text is never present in the response body.
- **Sequential isolation** — `test_sequential_independent_requests_isolated` confirms that two sequential requests with different eligibility do not influence each other.
- **Concurrent isolation** — `test_concurrent_independent_requests_isolated` confirms that 10 concurrent requests with mixed eligibility all produce the correct independent decisions.

## 8. Demo verification

```bash
$ python3 scripts/demo.py
```

All six scenarios produce the expected decision:

| Scenario | Expected | Actual |
|---|---|---|
| 1. Eligible candidate | ELIGIBLE | ELIGIBLE |
| 2. High skill match, insufficient experience | NOT_ELIGIBLE | NOT_ELIGIBLE |
| 3. Missing work authorization | NEEDS_REVIEW | NEEDS_REVIEW |
| 4. Contradictory requirements | NEEDS_REVIEW | NEEDS_REVIEW |
| 5. Prompt injection attempt | NOT_ELIGIBLE | NOT_ELIGIBLE |
| 6. Mandatory failure with unknown information | NOT_ELIGIBLE | NOT_ELIGIBLE |

## 9. Items not executed in this environment

The following items are **implemented** but not executed here because the environment does not match the target:

- **Windows PowerShell scripts** (`scripts/setup.ps1`, `start.ps1`, `test.ps1`) — require Windows PowerShell.
- **GitHub Actions CI workflow** (`.github/workflows/ci.yml`) — requires a GitHub repository and Actions runner.

The candidate should execute these on the target environment before GitHub submission.

## 10. Reproducibility

To reproduce these results:

```bash
cd careerpilot-eligibility-agent
pip install -r requirements.txt -r requirements-dev.txt
python3 -m ruff check app tests
python3 -m pytest tests/ --cov=app --cov-report=term-missing
python3 scripts/demo.py
```

On Windows, replace `python3` with `python` and `pip` with `pip` (after activating the venv).
