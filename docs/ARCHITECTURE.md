# BriefReady Architecture

> The backend described here is implemented. The frontend is still the Milestone 1 shell. Anything marked **planned** does not exist yet.

## 1. Guiding principle

**The LLM proposes, the backend validates and decides, and a human reviews.**

- The LLM is an untrusted suggestion engine. Its output is never shown to the user as fact without checks.
- The backend owns correctness. It validates structure with Pydantic and checks evidence against the source brief. It decides what is accepted, flagged or rejected.
- The human has the final say. Every scope item is explicitly accepted, edited or rejected in the UI.

## 2. Components

### 2.1 Frontend: `frontend/`

React 19, TypeScript, Vite and Tailwind CSS v4. It is a static SPA with no server-side rendering.

| Path | Responsibility |
|---|---|
| `src/main.tsx` | Mounts the React root. |
| `src/App.tsx` | Page layout: header, workspace grid and footer. |
| `src/components/AppHeader.tsx` | Brand and API status. |
| `src/components/ApiStatus.tsx` | Live backend status based on `GET /health`, with a Retry button. |
| `src/components/BriefInputPanel.tsx` | Brief textarea. Holds local state only. The Analyze button is disabled in M1. |
| `src/components/ResultsPanel.tsx` | Empty state for results, plus a short description of how the review flow is designed to work. |
| `src/components/Panel.tsx` | Shared card container. |
| `src/hooks/useApiHealth.ts` | Fetches `/health` with a 5 s timeout and abort-on-unmount. Exposes `checking`, `online` and `offline` states. |
| `src/lib/api.ts` | The only module that talks to the backend. Reads `VITE_API_BASE_URL`. |

Responsibilities:

- Render input and results, and capture human review decisions (planned).
- **Never** hold secrets or call an LLM directly. `VITE_*` variables are public by design.
- Treat the backend as the source of truth for analysis results.

### 2.2 Backend: `backend/`

Python 3.12+, FastAPI and Pydantic v2 / pydantic-settings.

| Path | Responsibility |
|---|---|
| `app/main.py` | `create_app(settings, provider)` factory: middleware, docs toggle, provider, service and routers. The module-level `app` is the ASGI entry point. |
| `app/core/config.py` | `Settings`, typed configuration from `BRIEFREADY_*` env vars and an optional `.env`. `get_settings()` is cached and injectable. |
| `app/api/routes/health.py` | `GET /health` liveness endpoint with a typed response model. |
| `tests/` | pytest suite using FastAPI's `TestClient`. Tests never read a developer's `.env`. |

Design decisions:

- **App factory and dependency injection.** `create_app()` takes a `Settings` object and overrides the `get_settings` dependency with it. Tests and deployments can then build fully isolated apps without mutating global state.
- **Fail fast on bad config.** Invalid values, such as an unknown `ENVIRONMENT` or `LOG_LEVEL`, raise a `ValidationError` at startup.
- **No required secrets.** Every setting has a safe default. `llm_api_key` is optional and typed as `SecretStr`, so it is masked in reprs and dumps. It is read only in `openai` mode.
- **Production hardening.** `/docs` and `/openapi.json` are disabled when `environment=production`. CORS uses an explicit origin allow-list and does not allow credentials.
- **Versioned API namespace.** Feature endpoints live under `/api/v1/…`. Operational endpoints such as `/health` stay at the root so load balancers and probes can reach them easily.

### 2.3 Analysis engine

| Module | Responsibility |
|---|---|
| `app/schemas/proposals.py` | What a model may propose. It has no field for a verdict. |
| `app/schemas/analysis.py`, `requests.py` | Response and request models. |
| `app/services/llm/` | Provider interface, the OpenAI adapter (the only place the API key is read), and the offline provider with three samples. |
| `app/services/validation/` | The [firewall](FIREWALL_RULES.md): quote matching, scopes of negations and conditions, amounts, contradictions. |
| `app/services/decisions/` | Lists of decisions each project type needs, questions for the client, readiness. |
| `app/services/analyses.py` | Runs the pipeline and applies reviews, edits and answers. |
| `app/services/brief.py` | Builds the export. |
| `app/services/sessions.py` | In-memory store with expiry and a size limit. |
| `app/api/middleware.py`, `errors.py` | Request ids, body and rate limits, one error shape. |

The validation and decision modules are pure functions of the source texts. They do no I/O, so they can be tested and measured without a model.

## 3. Data flow

```text
brief ─▶ provider (OpenAI, or offline) ─▶ proposals            LLM PROPOSES
                                             │
        client's own text ──────────────┐    ▼
                                        ├─▶ firewall ─▶ CONFIRMED | UNCLEAR + reasons
                                        ├─▶ contradictions
                                        └─▶ decisions ─▶ questions, readiness
                                             │                 BACKEND DECIDES
                                             ▼
                    review · edit wording · record client answer  HUMAN REVIEWS
                                             │
                                             ▼
                              brief: only confirmed AND approved
```

After every edit or client answer, **all** verdicts are derived again from the stored texts. An approval is withdrawn when the item it was given for is no longer confirmed or its wording changed. Each item has a `revision`, so a reviewer cannot approve a version they have not seen.

A client answer is added as a new source. The original brief is never altered. An answer to a contradiction replaces the older conflicting statements (rule CON-02).

## 4. Cross-cutting concerns

| Concern | Approach |
|---|---|
| Secrets | Server-side only, from the environment. `.env` is git-ignored and `.env.example` holds placeholders. |
| Configuration | pydantic-settings with the `BRIEFREADY_` prefix, typed and validated at startup. |
| CORS | Explicit allow-list (`BRIEFREADY_CORS_ORIGINS`) with no credentials. |
| Testing | Backend: pytest + `TestClient`. Frontend: type-check and production build. Frontend unit tests come in a later milestone. |
| Lint/format | Backend: ruff (pycodestyle, pyflakes, isort, bugbear, pyupgrade, bandit). Frontend: oxlint and the TypeScript strict checks from the Vite template. |

## 5. Out of scope for now

- Database and persistence
- Authentication and user accounts
- Third-party integrations
