# BriefReady

**An evidence-first project scoping assistant for freelancers and small teams.**

You paste in a client brief: an email, call notes or an RFP excerpt. BriefReady turns it into a draft project scope. Every scope item is traceable to the words in the brief that support it, and nothing becomes part of the scope until you have reviewed it.

> **Core principle:** the LLM proposes, the backend validates and decides, and a human reviews.

## Project status

| Area | Status |
|---|---|
| Backend: analysis, evidence checks, contradictions, missing decisions, review, export, rules explorer | ✅ Implemented and tested |
| Offline mode with four sample briefs (including the one-sentence bakery demo), no API key needed | ✅ Implemented and tested |
| OpenAI extraction (with strict JSON schema & one repair retry) | ⚠️ Implemented, tested with simulated responses only. **Not yet run against the live API.** |
| Frontend: full 3-column evidence-gated workspace, interactive highlights, review/edit/answer flow, brief editor, checklists modal, copy/download/print | ✅ Implemented and built |
| Database, accounts, third-party CRM/chat integrations | ⏭️ Intentionally omitted for MVP per architecture spec (in-memory sessions, privacy-first) |

BriefReady reduces unsupported assumptions but does not eliminate them. On its latest test with unseen briefs it wrongly confirmed 20 of 62 unsupported proposals, so a human must check every item. Details: [docs/EVALUATION.md](docs/EVALUATION.md).

## Architecture at a glance

```text
┌──────────────────────────┐   HTTP/JSON    ┌───────────────────────────┐
│ frontend/  (browser)     │ ─────────────▶ │ backend/  (FastAPI)       │
│ React · TS · Vite · TW   │                │ Pydantic models, settings │
│ No secrets, ever         │ ◀───────────── │ Holds all secrets         │
└──────────────────────────┘                └───────────────────────────┘
                                                        │ (optional)
                                                        ▼
                                                   LLM provider
```

- **frontend/** is a static single-page app. It knows only the backend's public URL.
- **backend/** is the only component that holds an API key or calls an LLM. It validates every model output against Pydantic schemas and the source brief before returning it.
- **docs/**: [API contract](docs/API_CONTRACT.md) · [frontend guide](docs/FRONTEND_INTEGRATION.md) · [architecture](docs/ARCHITECTURE.md) · [firewall rules](docs/FIREWALL_RULES.md) · [evaluation](docs/EVALUATION.md) · [security and limits](docs/SECURITY_AND_LIMITS.md) · [technical audit](docs/TECHNICAL_AUDIT.md)

## Repository layout

```text
BriefReady/
├── backend/
│   ├── app/
│   │   ├── api/                   # routes, middleware, errors
│   │   ├── core/config.py         # environment-based Settings
│   │   ├── schemas/               # request, response and proposal models
│   │   ├── services/              # llm, validation, decisions, sessions, export
│   │   └── main.py                # app factory + ASGI entry point
│   ├── evaluation/                # labelled briefs and stored results
│   ├── scripts/                   # evaluation, sample check, OpenAPI export
│   ├── tests/                     # pytest suite
│   ├── .env.example               # placeholders only
│   └── pyproject.toml             # deps + ruff + pytest config
├── frontend/
│   ├── src/
│   │   ├── components/            # UI components
│   │   ├── hooks/                 # React hooks (useApiHealth)
│   │   ├── lib/api.ts             # backend client
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── .env.example               # public, non-secret settings only
│   └── package.json
├── docs/
├── .gitignore
└── README.md
```

## Prerequisites

- **Python 3.12+** (tested on 3.12 and 3.13)
- **Node.js 20.19+ or 22.12+** with npm (tested on Node 24)

## Backend setup

Run these from the `backend/` folder.

**Windows (PowerShell)**

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
copy .env.example .env        # optional; every setting has a safe default
uvicorn app.main:app --reload --port 8000
```

**macOS / Linux**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env          # optional; every setting has a safe default
uvicorn app.main:app --reload --port 8000
```

Then open <http://localhost:8000/health>. Interactive docs are at <http://localhost:8000/docs> (turned off when `BRIEFREADY_ENVIRONMENT=production`).

### Backend configuration

All settings are environment variables prefixed with `BRIEFREADY_`. The backend reads them from the process environment or from `backend/.env`, which is read relative to the working directory, so start the server from `backend/`. **None are required.** The API runs without any credentials.

| Variable | Default | Purpose |
|---|---|---|
| `BRIEFREADY_ENVIRONMENT` | `development` | `development`, `test` or `production` |
| `BRIEFREADY_LOG_LEVEL` | `INFO` | Python log level |
| `BRIEFREADY_CORS_ORIGINS` | `http://localhost:5173` | Comma-separated allowed browser origins |
| `BRIEFREADY_LLM_PROVIDER` | `fixture` | `fixture` (offline), `gemini` (free tier), `groq` (free tier), `openrouter` (free models), `ollama` (local free, no key), or `openai` |
| `BRIEFREADY_LLM_API_KEY` | *(unset)* | Needed for hosted providers (`gemini`, `groq`, `openrouter`, `openai`). Not needed for `fixture` or `ollama`. |
| `BRIEFREADY_LLM_MODEL` | *(per provider)* | Default: `gemini-3-flash-preview` (gemini; fast alt: `gemini-flash-lite-latest`), `llama-3.3-70b-versatile` (groq), `meta-llama/llama-3.3-70b-instruct:free` (openrouter), `llama3.2` (ollama), `gpt-5.4-mini` (openai) |
| `BRIEFREADY_LLM_BASE_URL` | *(per provider)* | Optional override for custom OpenAI-compatible endpoints or remote Ollama |

Limits and timeouts are listed in [backend/.env.example](backend/.env.example).

### Try it

```bash
curl -s http://localhost:8000/api/v1/analyses \
  -H 'Content-Type: application/json' \
  -d '{"brief": "We need a 5-page website with a blog. Our budget is $5,000. Maybe a shop later."}'
```

Without a key, the three briefs from `GET /api/v1/samples` replay recorded proposals, and any other text goes through a simple rule-based extractor. `meta.proposal_source` says which one was used. The checks are the same in every mode.

To use OpenAI, set `BRIEFREADY_LLM_PROVIDER=openai` and `BRIEFREADY_LLM_API_KEY` in `backend/.env`. The brief is then sent to OpenAI.

Sessions are held in memory: run a single worker process.

### Backend quality checks

```bash
python -m pytest              # run tests
ruff check .                  # lint
ruff format --check .         # formatting check (drop --check to apply)
python scripts/check_example.py               # samples keep their promises
python scripts/export_openapi.py --check      # docs/openapi.json is current
python scripts/run_evaluation.py evaluation/dataset.jsonl
```

## Frontend setup

Run these from the `frontend/` folder.

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

Optional: to point the UI at a backend other than `http://localhost:8000`, copy `.env.example` to `.env.local` and set `VITE_API_BASE_URL`. Every `VITE_*` value is compiled into public JavaScript, so **never put secrets in frontend env files.**

### Frontend quality checks

```bash
npm run build                 # type-check + production build into dist/
npm run lint                  # oxlint
npm run typecheck             # TypeScript only
npm run preview               # serve the production build locally
```

## Running both together

1. Terminal 1: start the backend (`uvicorn app.main:app --reload --port 8000` in `backend/`).
2. Terminal 2: start the frontend (`npm run dev` in `frontend/`).
3. Open <http://localhost:5173>. The header shows **API online** when the frontend can reach `GET /health`, or **API unreachable** with a Retry button when it can't.

## Security notes

- `.env`, `.env.*` and `*.local` are git-ignored. Only `.env.example` files are tracked, and they contain placeholders only.
- The frontend contains no API keys and never will. LLM access is server-side only.
- In the backend, secrets are typed as `SecretStr` so they are masked in logs and reprs.
