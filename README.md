# CareerPilot — Intelligent Job Eligibility Agent

**Version:** 1.0.0
**Candidate:** Ganesh Dasari
**Target role:** Founding AI & Agentic Systems Intern
**Organization:** CareerPilot AI

A standalone, deterministic, security-first, explainable eligibility evaluation system. It evaluates synthetic candidate profiles against synthetic job descriptions and returns one of three business decisions — `ELIGIBLE`, `NOT_ELIGIBLE`, `NEEDS_REVIEW` — with requirement-level evidence, transparent scores, and independent decision verification.

The system runs locally on a developer laptop. **Zero infrastructure cost. No external LLM. No database. No GPU. No paid APIs.**

---

## 1. Project overview

CareerPilot's eligibility agent ingests a structured candidate profile and a structured job description, normalizes the job's requirements, evaluates each one against the candidate, detects contradictions, computes transparent confidence and matching scores, *independently verifies* the final decision, and returns a structured JSON response with per-requirement explanations.

It is intentionally **deterministic**. There is no LLM in the loop, no probability over hiring outcomes, no autonomous agent that can be socially engineered. Every decision can be reproduced byte-for-byte from the same inputs.

### Features

- FastAPI REST API with Swagger UI and OpenAPI schema.
- Pydantic v2 strict input validation (`extra="forbid"`, enums, bounds, sizes).
- Five-stage agentic-style workflow with request-scoped state.
- Deterministic requirement extraction and normalization (no substring matching).
- Conflict detection for contradictory job requirements.
- Transparent confidence and matching scores with documented formulas.
- Independent decision verifier that rejects inconsistent proposals.
- Advisory prompt-injection detection on untrusted free-text fields.
- Independent request-body size enforcement (not relying on `Content-Length`).
- Stateless processing — no cross-request data leakage.
- 91 automated tests, 93% line+branch coverage on `app/`.
- Six synthetic demonstration scenarios with a CLI demo script.
- GitHub Actions CI workflow (lint + tests + coverage).
- Windows PowerShell setup/start/test scripts.

---

## 2. Assessment objective

Build a complete, executable, assessment-ready software project that:

- Processes structured candidate information.
- Processes structured job requirements.
- Extracts and normalizes eligibility requirements.
- Evaluates mandatory and optional qualifications.
- Detects missing information and contradictory requirements.
- Prevents eligibility rule manipulation and resists prompt injection.
- Calculates transparent confidence scores.
- Independently verifies final decisions.
- Returns structured, explainable API responses.

The implementation is suitable for technical evaluation and a live debugging interview.

---

## 3. Technology stack

| Component | Technology |
|---|---|
| Language | Python 3.11+ (developed and tested on 3.12) |
| Backend framework | FastAPI |
| Data validation | Pydantic v2 |
| Application server | Uvicorn |
| Testing | Pytest, HTTPX |
| Coverage | pytest-cov |
| Lint | Ruff |
| API docs | Swagger UI, OpenAPI 3 |
| Architecture diagrams | Mermaid |
| Version control | Git + GitHub |
| CI | GitHub Actions |
| Optional container | Docker |

No external LLM, no vector database, no SQL/NoSQL store, no message queue, no GPU, no paid service.

---

## 4. Architecture summary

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

The workflow is sequential and deterministic. Each agent receives the request-scoped `WorkflowState`, mutates it, and hands it to the next stage. There is no shared global state, no asynchronous orchestration, no event bus.

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the full diagram, sequence diagram, component responsibilities, and request lifecycle.

---

## 5. Installation (Windows)

### Prerequisites

- Windows 11 (or any OS with Python 3.11/3.12).
- Python 3.11 or 3.12 on PATH.
- Git.

### Option A — using the provided PowerShell script

```powershell
git clone <repository-url>
cd careerpilot-eligibility-agent
.\scripts\setup.ps1
```

### Option B — manual

```powershell
git clone <repository-url>
cd careerpilot-eligibility-agent
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

> The scripts do **not** require administrator permissions and do **not** change the system-wide PowerShell execution policy. If your session blocks local scripts, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` for the current session only.

---

## 6. Running the application

### Start the API (Windows)

```powershell
.\scripts\start.ps1
```

Or manually:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Application status and version. |
| GET | `/api/v1/metadata` | Supported decisions, categories, precedence, scoring formulas, workflow stages. |
| POST | `/api/v1/evaluate` | Evaluate a candidate against a job. |
| GET | `/docs` | Swagger UI. |
| GET | `/redoc` | ReDoc documentation. |
| GET | `/openapi.json` | OpenAPI 3 schema. |

Default local server: <http://127.0.0.1:8000>
Swagger UI: <http://127.0.0.1:8000/docs>

---

## 7. REST API

### `POST /api/v1/evaluate`

Request body:

```json
{
  "candidate": { ... CandidateProfile ... },
  "job": { ... JobDescription ... }
}
```

Response (200 OK for any business decision):

```json
{
  "evaluation_id": "eval-...",
  "candidate_id": "candidate-001",
  "job_id": "job-001",
  "decision": "ELIGIBLE",
  "confidence_score": 1.0,
  "matching_score": 1.0,
  "supporting_reasons": ["..."],
  "missing_qualifications": [],
  "unresolved_information": [],
  "detected_conflicts": [],
  "security_warnings": [],
  "requirement_counts": {
    "total_mandatory": 8,
    "passed": 8,
    "failed": 0,
    "unknown": 0,
    "conflicting": 0,
    "optional_satisfied": 1
  },
  "requirement_evaluations": [
    {
      "requirement_id": "skill.mandatory.0",
      "category": "skill",
      "mandatory": true,
      "expected": { "skill": "Python" },
      "observed": { "matched_skill": "Python" },
      "status": "PASS",
      "reason_code": "MANDATORY_SKILL_MATCH",
      "explanation": "Required skill 'Python' is present in the candidate profile."
    }
  ],
  "decision_verified": true,
  "workflow_trace": [
    "INPUT_VALIDATED",
    "REQUIREMENTS_EXTRACTED",
    "ELIGIBILITY_EVALUATED",
    "DECISION_VERIFIED",
    "RESPONSE_GENERATED"
  ]
}
```

### Status codes

| Code | Meaning |
|---|---|
| 200 | Valid business decision (including `NOT_ELIGIBLE`). |
| 413 | Request body exceeds the size limit. |
| 422 | Malformed JSON or schema validation failure. |
| 500 | Internal workflow integrity failure (sanitized). |

`NOT_ELIGIBLE` is a **business decision** returned with HTTP 200, not an HTTP authorization error.

---

## 8. Decision precedence

The evaluator proposes a decision by applying these rules **in order**:

| # | Rule | Result |
|---|---|---|
| 1 | Material contradiction in mandatory requirements | `NEEDS_REVIEW` |
| 2 | Any definitive mandatory `FAIL` (no contradiction) | `NOT_ELIGIBLE` |
| 3 | Unresolved mandatory `UNKNOWN` (no failures) | `NEEDS_REVIEW` |
| 4 | All mandatory requirements satisfied | `ELIGIBLE` |
| 5 | No meaningful mandatory requirements | `NEEDS_REVIEW` |

**Architectural assumption (documented):** when a mandatory `FAIL` and a mandatory `UNKNOWN` coexist and there is no material contradiction, the decision is `NOT_ELIGIBLE`. The reasoning is that a definitive negative is more informative than an unresolved unknown; surfacing `NEEDS_REVIEW` in that case would hide a definitive disqualification.

The verifier independently re-derives the decision and rejects the proposal if it disagrees.

---

## 9. Confidence scoring

```
Confidence Score = Resolved Applicable Mandatory Requirements
                   / Total Applicable Mandatory Requirements
```

A requirement is **resolved** if its status is `PASS` or `FAIL`. `UNKNOWN` and `CONFLICT` are unresolved.

Range: `[0.0, 1.0]`. Rounded to 4 decimal places. Zero-denominator → `0.0`.

**Confidence is an information-completeness indicator, not a statistically calibrated hiring probability.** A candidate can have `confidence_score = 1.0` and still be `NOT_ELIGIBLE` (every requirement was resolved, but at least one was a definitive `FAIL`).

---

## 10. Matching scoring

```
Matching Score = Passed Applicable Mandatory Requirements
                 / Total Applicable Mandatory Requirements
```

Range: `[0.0, 1.0]`. Rounded to 4 decimal places. Zero-denominator → `0.0`. Optional skills are reported separately as `optional_satisfied` and **do not** affect the matching score or the decision.

---

## 11. Security controls

- Strict Pydantic validation (`extra="forbid"`, enums, numeric bounds, string length, collection size).
- Independent request-body size enforcement (256 KiB default), not relying on `Content-Length`.
- All free-text fields (`candidate.notes`, `job.description_text`) are untrusted and never influence the decision.
- Advisory prompt-injection detection surfaces warnings but never rejects requests.
- Validation errors are sanitized — submitted values are never echoed back.
- Stateless processing — no cross-request data leakage by construction.
- No `eval`, `exec`, unsafe deserialization, or dynamic configuration overrides.

See [docs/SECURITY.md](docs/SECURITY.md) for the full threat model.

---

## 12. Automated testing

```powershell
.\scripts\test.ps1
```

Or manually:

```powershell
.\.venv\Scripts\Activate.ps1
pytest tests/ --cov=app --cov-report=term-missing
```

The suite contains 91 tests across 7 modules:

| Module | Focus |
|---|---|
| `test_eligibility.py` | Decision precedence, normalization, all category-specific evaluations. |
| `test_validation.py` | Schema rejection of malformed, oversized, and adversarial inputs. |
| `test_security.py` | Prompt injection, sensitive-data echo, sequential + concurrent isolation. |
| `test_scoring.py` | Confidence and matching formulas, boundaries, zero-denominator. |
| `test_verifier.py` | Independent decision verification with injected wrong proposals. |
| `test_workflow.py` | Workflow trace ordering, response-before-verification guard. |
| `test_api.py` | End-to-end via FastAPI TestClient: 200/413/422, OpenAPI, metadata. |

See [docs/TEST_REPORT.md](docs/TEST_REPORT.md) for the actual executed results.

---

## 13. Live demonstration

### CLI demo

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/demo.py
```

Runs the six synthetic scenarios from `examples/` and prints per-requirement evidence for each.

### Swagger UI

1. Start the API: `.\scripts\start.ps1`.
2. Open <http://127.0.0.1:8000/docs>.
3. Click **POST /api/v1/evaluate** → **Try it out**.
4. Paste a request body (one of the `examples/*.json` files works directly after removing the `expected_decision` field).
5. Click **Execute**.

To modify candidate or job fields during a live interview, edit the JSON in the Swagger request body and re-execute.

---

## 14. Known limitations

See [docs/LIMITATIONS.md](docs/LIMITATIONS.md). Headlines:

- Structured inputs only — limited natural-language interpretation.
- Tiny, explicit skill-alias map; not a universal skills ontology.
- No external verification of candidate claims (no background checks, no legal work-authorization verification).
- Confidence is not a calibrated hiring probability.
- Prototype-level deployment — not production-grade security.
- Cannot detect every adversarial text pattern.

---

## 15. AI-assisted development disclosure

This project was developed with AI assistance. See [docs/AI_DISCLOSURE.md](docs/AI_DISCLOSURE.md) for the full disclosure. The candidate (Ganesh Dasari) is responsible for understanding, defending, and modifying the submitted code.

---

## 16. Repository layout

```
careerpilot-eligibility-agent/
├── app/                # Application source (api, core, schemas, agents, services, utils)
├── tests/              # 91 pytest tests
├── examples/           # 6 synthetic scenarios
├── docs/               # 9 markdown documents
├── scripts/            # PowerShell + Python demo
├── .github/workflows/  # CI
├── requirements*.txt
├── pyproject.toml
├── Dockerfile
└── README.md
```

---

## 17. License

MIT — see `pyproject.toml`. The project uses exclusively synthetic data and contains no real candidate information, no credentials, and no proprietary employer code.
