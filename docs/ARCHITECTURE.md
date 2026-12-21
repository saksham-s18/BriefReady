# BriefReady Architecture

> Status: **Milestone 1 (foundation).** This document describes what exists today and the intended shape of what comes next. Anything marked **planned** is not implemented yet.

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
| `app/main.py` | `create_app(settings)` factory: CORS, docs toggle and routers. The module-level `app` is the ASGI entry point. |
| `app/core/config.py` | `Settings`, typed configuration from `BRIEFREADY_*` env vars and an optional `.env`. `get_settings()` is cached and injectable. |
| `app/api/routes/health.py` | `GET /health` liveness endpoint with a typed response model. |
| `tests/` | pytest suite using FastAPI's `TestClient`. Tests never read a developer's `.env`. |

Design decisions:

- **App factory and dependency injection.** `create_app()` takes a `Settings` object and overrides the `get_settings` dependency with it. Tests and deployments can then build fully isolated apps without mutating global state.
- **Fail fast on bad config.** Invalid values, such as an unknown `ENVIRONMENT` or `LOG_LEVEL`, raise a `ValidationError` at startup.
- **No required secrets.** Every setting has a safe default. `llm_api_key` is optional and typed as `SecretStr`, so it is masked in reprs and dumps. Nothing reads it in M1.
- **Production hardening.** `/docs` and `/openapi.json` are disabled when `environment=production`. CORS uses an explicit origin allow-list and does not allow credentials.
- **Versioned API namespace.** Feature endpoints will live under `/api/v1/…`. Operational endpoints such as `/health` stay at the root so load balancers and probes can reach them easily.

### 2.3 Planned backend modules (not implemented)

These are listed so contributors know where code will go. None of them exist yet.

| Planned module | Responsibility |
|---|---|
| `app/schemas/` | Pydantic request and response models for analyses, scope items and evidence spans. |
| `app/services/llm/` | A provider-agnostic LLM client interface and one concrete adapter. It is the only place an API key is read. |
| `app/services/validation/` | Deterministic checks on LLM output: schema validity, evidence quotes that actually occur in the brief, and offsets that match. |
| `app/api/routes/analyses.py` | `POST /api/v1/analyses`. |

## 3. Data flow

### 3.1 Today (M1)

```text
Browser ──GET /health──▶ FastAPI ──▶ { status: "ok", service, version, environment }
   │
   └─ The brief textarea is local React state only and is never transmitted.
```

### 3.2 Planned analysis flow (M2+, subject to change)

```text
1. User pastes the brief ──▶ frontend
2. frontend ──POST /api/v1/analyses { brief }──▶ backend
3. backend validates the input (length, encoding)
4. backend ──prompt + brief──▶ LLM provider            (LLM PROPOSES)
5. LLM returns candidate scope items with quoted evidence
6. backend validates each item:                         (BACKEND VALIDATES & DECIDES)
     • JSON parses into the Pydantic schema, or the item is rejected
     • each evidence quote occurs verbatim in the brief, or the item is flagged "unsupported"
     • items are assigned a status: supported | needs_review | rejected
7. backend ──validated items + statuses──▶ frontend
8. user accepts, edits or rejects each item             (HUMAN REVIEWS)
```

Persistence of reviews is out of scope until a later milestone. There is no database yet.

## 4. Cross-cutting concerns

| Concern | Approach |
|---|---|
| Secrets | Server-side only, from the environment. `.env` is git-ignored and `.env.example` holds placeholders. |
| Configuration | pydantic-settings with the `BRIEFREADY_` prefix, typed and validated at startup. |
| CORS | Explicit allow-list (`BRIEFREADY_CORS_ORIGINS`) with no credentials. |
| Testing | Backend: pytest + `TestClient`. Frontend: type-check and production build. Frontend unit tests come in a later milestone. |
| Lint/format | Backend: ruff (pycodestyle, pyflakes, isort, bugbear, pyupgrade, bandit). Frontend: oxlint and the TypeScript strict checks from the Vite template. |

## 5. Explicitly out of scope for M1

- Database and persistence
- Authentication and user accounts
- Third-party integrations
- The AI extraction and validation pipeline
