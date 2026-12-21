# BriefReady

**An evidence-first project scoping assistant for freelancers and small teams.**

You paste in a client brief: an email, call notes or an RFP excerpt. BriefReady is being built to turn it into a draft project scope. Every scope item will be traceable to the words in the brief that support it, and nothing becomes part of the scope until you have reviewed it.

> **Core principle:** the LLM proposes, the backend validates and decides, and a human reviews.

## Project status: Milestone 1 (foundation)

| Area | Status |
|---|---|
| Monorepo layout, tooling, docs | ✅ Done |
| Backend: FastAPI app, env-based config, `GET /health`, tests | ✅ Done |
| Frontend: React + TypeScript + Vite + Tailwind workspace shell with a live API status indicator | ✅ Done |
| Brief analysis (`POST /api/v1/analyses`) | ⏳ **Planned. Not implemented.** |
| Database, authentication, third-party integrations | ❌ Out of scope for now |

The **Analyze brief** button in the UI is intentionally disabled. This build does not send the brief anywhere.

## Architecture at a glance

```text
┌──────────────────────────┐   HTTP/JSON    ┌───────────────────────────┐
│ frontend/  (browser)     │ ─────────────▶ │ backend/  (FastAPI)       │
│ React · TS · Vite · TW   │                │ Pydantic models, settings │
│ No secrets, ever         │ ◀───────────── │ Holds all secrets         │
└──────────────────────────┘                └───────────────────────────┘
                                                        │ (planned, M2+)
                                                        ▼
                                                   LLM provider
```

- **frontend/** is a static single-page app. It knows only the backend's public URL.
- **backend/** is the only component that will ever hold an API key or call an LLM. It validates every model output against Pydantic schemas and the source brief before returning it.
- **docs/** holds the [architecture](docs/ARCHITECTURE.md) and the [API contract](docs/API_CONTRACT.md).

## Repository layout

```text
BriefReady/
├── backend/
│   ├── app/
│   │   ├── api/routes/health.py   # GET /health
│   │   ├── core/config.py         # environment-based Settings
│   │   └── main.py                # app factory + ASGI entry point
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
│   ├── ARCHITECTURE.md
│   └── API_CONTRACT.md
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
| `BRIEFREADY_LLM_API_KEY` | *(unset)* | Reserved for the analysis milestone. Unused in M1. |

### Backend quality checks

```bash
python -m pytest              # run tests
ruff check .                  # lint
ruff format --check .         # formatting check (drop --check to apply)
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
