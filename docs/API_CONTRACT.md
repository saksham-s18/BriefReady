# BriefReady API Contract

- **Version:** 0.1.0 (Milestone 1)
- **Base URL (local):** `http://localhost:8000`
- **Format:** JSON (`application/json`, UTF-8)
- **Auth:** none in M1

| Endpoint | Method | Status |
|---|---|---|
| `/health` | `GET` | ✅ **Implemented** |
| `/api/v1/analyses` | `POST` | ⏳ **PLANNED, NOT IMPLEMENTED.** Calling it today returns `404`. |

When `BRIEFREADY_ENVIRONMENT` is not `production`, the server also serves the machine-readable schema at `/openapi.json` and interactive docs at `/docs`. Treat this document as the human-readable contract. If the two disagree, the running server's `/openapi.json` reflects what is actually implemented.

---

## `GET /health` ✅ Implemented

A liveness check. It confirms the API process is running. It makes no external calls and needs no credentials.

### Request

No parameters and no body.

### Response `200 OK`

```json
{
  "status": "ok",
  "service": "BriefReady API",
  "version": "0.1.0",
  "environment": "development"
}
```

| Field | Type | Description |
|---|---|---|
| `status` | `"ok"` | Always `"ok"` when the process can serve requests. |
| `service` | string | Service name. |
| `version` | string | Backend application version. |
| `environment` | `"development"` \| `"test"` \| `"production"` | The configured environment. |

The response never includes secrets or configuration values beyond those listed above. A test verifies this.

### Example

```bash
curl http://localhost:8000/health
```

---

## `POST /api/v1/analyses` ⏳ PLANNED. NOT IMPLEMENTED.

> **This endpoint does not exist yet.** The shape below is a draft to guide the next milestone. It will change as the extraction pipeline is designed. Do not build clients against it yet.

Purpose: submit a client brief and receive **validated** candidate scope items. Each item carries evidence quoted from the brief and a backend-assigned validation status.

### Draft request

```json
{
  "brief": "We need a marketing site with a blog and a contact form…"
}
```

| Field | Type | Draft rules |
|---|---|---|
| `brief` | string | Required. Non-empty after trimming. Maximum length to be decided. |

### Draft response `200 OK`

```json
{
  "analysis_id": "string",
  "items": [
    {
      "id": "string",
      "title": "string",
      "description": "string",
      "evidence": [
        { "quote": "exact text from the brief", "start": 0, "end": 0 }
      ],
      "status": "supported | needs_review | rejected",
      "validation_notes": ["string"]
    }
  ]
}
```

Draft semantics:

- `evidence[].quote` must occur verbatim in the submitted brief at the given character offsets. The **backend** enforces this, not the LLM.
- `status` is assigned by the backend's deterministic validation:
  - `supported`: the item has at least one evidence quote that passes verification.
  - `needs_review`: the evidence is missing or failed verification. The item is shown to the user with a warning, not as fact.
  - `rejected`: the item failed schema validation. Whether rejected items are returned at all is still to be decided.
- Human accept/edit/reject decisions are a frontend concern for now. A persistence endpoint will be designed later.

### Draft errors

| Status | When |
|---|---|
| `422 Unprocessable Entity` | The request body fails validation (FastAPI default error shape). |
| `502 Bad Gateway` | The LLM provider failed or returned output that could not be used at all. |
| `503 Service Unavailable` | Analysis is not configured on this server (no LLM credentials). |

---

## Conventions

- Feature endpoints are versioned under `/api/v1`. Operational endpoints such as `/health` are unversioned at the root.
- Field names use `snake_case`.
- Errors use FastAPI's default `{"detail": ...}` shape unless a later milestone defines otherwise.
- CORS: only origins listed in `BRIEFREADY_CORS_ORIGINS` may call the API from a browser. Credentials are not allowed.
