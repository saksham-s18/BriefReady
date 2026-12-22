# Technical audit

Date: 2026-12-22. Scope: the backend at commit `b264b9d`, and the analysis engine built on top of it. The frontend was read but not changed.

## Starting point

The repository held one commit: a FastAPI app with `GET /health`, typed settings, 13 passing tests and a frontend shell. There was no analysis endpoint, firewall, contradiction check, sample mode or evaluation. Those parts are therefore new work, not improvements of existing code.

## Findings

The findings below were found by running the code. "Status" is the state after this work.

| ID | Severity | Where | Problem and how to reproduce | Fix | Regression test | Status |
|---|---|---|---|---|---|---|
| A-01 | High | `api/` | `POST /api/v1/analyses` returned 404 | Implemented | `test_api.py` | Fixed |
| A-02 | Medium | `main.py` | CORS allowed only GET and POST, so a browser could not edit or delete | PATCH and DELETE allowed, `X-Request-ID` and `Retry-After` exposed | `test_api.py` | Fixed |
| A-03 | Medium | `main.py` | No body limit, rate limit or uniform error shape | Middleware and error handlers | `test_api.py`, `test_resources.py` | Fixed |
| E-01 | Critical | `firewall.py` | "We need a blog." confirmed the title "No blog", because the title's own negation was ignored | Yes/no is compared per word, in titles and descriptions | `test_blind_regressions.py` | Fixed |
| E-02 | Critical | `quantities.py`, `contradictions.py` | A crafted 20,000 character brief ran for over 10 minutes (regex backtracking, all-pairs comparison) | Bounded patterns, indexed lookups, caps; worst case now 2.1 s | `test_resources.py` | Fixed |
| E-03 | High | `scopes.py` | A refusal placed after the quoted words was missed: "GPS tracking? Absolutely not.", "camera: no, too expensive" | Replies and trailing refusals cover what they answer | `test_firewall.py`, `test_blind_regressions.py` | Fixed |
| E-04 | High | `scopes.py` | Second-hand or dropped ideas read as requests: "a colleague suggested Squarespace", "I was going to ask for..." | Treated as hedges | `test_blind_regressions.py` | Fixed |
| E-05 | High | `firewall.py` | "Our in-house designer Nik will provide the layouts" became freelancer work | The client's people are recognised | `test_blind_regressions.py` | Fixed |
| E-06 | High | `contradictions.py` | Indirect conflicts missed: Laravel against "no PHP", 40% upfront against "never pay before delivery" | New fact types | `test_blind_regressions.py` | Fixed |
| E-07 | Medium | `requests.py` | A lone surrogate in JSON crashed the error response | Rejected with 422, input is not echoed | `test_api.py` | Fixed |
| E-08 | Medium | `scopes.py` | "a blog, a gallery and maybe a shop" made the whole list optional | The hedge covers only its own item | `test_firewall.py` | Fixed |
| E-09 | High | `validation/` | On unseen briefs, 20 of 62 unsupported proposals are confirmed and 0 of 6 contradictions found ([evaluation](EVALUATION.md)) | Suggested: a second model check that may only downgrade | - | **Open** |
| O-01 | High | `openai_provider.py` | Never run against the live API; no key was available | Needs one run with a real key | - | **Open** |
| O-02 | High | whole API | No authentication; the id is the only protection | Needs accounts | - | **Open, by scope** |
| O-03 | Medium | `sessions.py` | Sessions are lost on restart and not shared between workers | Needs a database | - | **Open, by scope** |

## Choices that differ from the original plan

- **Two verdicts, not three.** The draft contract had `rejected` items. Malformed proposals are only counted in `meta.rejected_proposals`; showing them would present model noise as content.
- **No agent framework, vector store or queue.** One model call plus deterministic checks covers the task.
- **Sample mode is the default.** The project runs without a key, and `meta.proposal_source` always says where proposals came from.

## Use of AI and third-party work

The backend, tests, evaluation data and these documents were written with an AI coding assistant (Claude Code). The evaluation labels were also written by AI agents; no human annotators were involved. Main libraries: FastAPI, Pydantic, Uvicorn, OpenAI Python SDK, pytest, Ruff.
