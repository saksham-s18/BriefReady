# Frontend integration guide

How to build the UI on the backend. Full types: [openapi.json](openapi.json). Endpoint reference: [API_CONTRACT.md](API_CONTRACT.md).

You can start without an API key. Run the backend as described in the README, then load a sample brief from `GET /api/v1/samples`.

To generate TypeScript types: `npx openapi-typescript ../docs/openapi.json -o src/lib/schema.ts`

## Calls in order

| Step | Call |
|---|---|
| Fill the "try a sample" menu | `GET /api/v1/samples` |
| Analyse | `POST /api/v1/analyses` with `{ brief, project_type? }` |
| Reload the page | `GET /api/v1/analyses/{id}` |
| Approve, reject or flag an item | `POST /api/v1/analyses/{id}/items/{item_id}/review` with `{ review_status, revision, note? }` |
| Change the wording | `PATCH /api/v1/analyses/{id}/items/{item_id}` with `{ revision, title?, description? }` |
| Record what the client answered | `POST /api/v1/analyses/{id}/answers` with `{ answer }` and the `decision_id`, `contradiction_id` or `item_id` of the question |
| Correct the project type | `PATCH /api/v1/analyses/{id}` with `{ project_type }` |
| Export | `GET /api/v1/analyses/{id}/brief` |
| Forget everything | `DELETE /api/v1/analyses/{id}` |

Review, edit and answer calls return the **whole updated analysis** (answers wrap it: `{ settled, reason, analysis }`). Replace your state with it. One change can affect other items, questions and readiness, so do not patch locally.

## Client helper

```ts
const BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(readonly status: number, readonly code: string, message: string,
              readonly requestId: string | null, readonly retryAfter: number | null) {
    super(message);
  }
}

export async function api<T>(method: string, path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    method,
    signal,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) return undefined as T;
  const data = await response.json();
  if (!response.ok) {
    const message = typeof data.detail === "string" ? data.detail : "Please check your input.";
    throw new ApiError(response.status, data.code, message, data.request_id,
                       Number(response.headers.get("Retry-After")) || null);
  }
  return data as T;
}

// const analysis = await api<Analysis>("POST", "/api/v1/analyses", { brief });
```

## What to show where

| UI part | Field |
|---|---|
| Confirmed column | `items` with `classification === "CONFIRMED"` |
| Unclear column | `items` with `classification === "UNCLEAR"`, plus each `findings[].explanation` and `.resolution` |
| "Not included" label | `item.excluded === true`: the client does **not** want this |
| Missing column | `decisions` with `status` `MISSING` or `UNCLEAR` |
| Questions to send | `questions`, already sorted by `rank` |
| Conflicts | `contradictions`, each with all conflicting `statements` |
| Readiness banner | `readiness.state`, `.summary`, `.reasons`, `.next_step` |
| Open decision counter | `decision_debt` |
| Deliverables checklist | `deliverables` |
| Injection warning | `warnings` |
| "The AI did not respond" notice | `meta.used_fallback`: the model failed and the offline extractor stepped in |
| "Sample data" or "offline" badge | `meta.proposal_source`: `sample:<name>`, `offline_rules` or `openai` |

Please show that last badge. Users should know when no AI model read their text.

## Highlighting evidence

Offsets match JavaScript string indexes:

```ts
const source = analysis.sources.find((s) => s.id === evidence.source_id)!;
const before = source.text.slice(0, evidence.start);
const quote = source.text.slice(evidence.start, evidence.end); // === evidence.quote
const after = source.text.slice(evidence.end);
```

Use `sources[].text`, not your textarea's value: browsers may change line endings. Render it as text, never with `dangerouslySetInnerHTML`.

## Rules the UI must respect

1. **Never compute a verdict in the browser.** Show `classification` as it is.
2. **Confirmed is not approved.** `classification` is the backend's verdict and `review.status` is the human's. The exported brief needs both.
3. Only `CONFIRMED` items can be approved. Disable the button for others; the server answers `409 item_not_confirmed`.
4. Send the `revision` you displayed. On `409 stale_revision`, reload the analysis and ask the user to look again.
5. Editing a title re-runs the rules. A confirmed item can become unclear and lose its approval. Tell the user.
6. An answer may be saved without settling the point (`settled: false`). Show `reason`.

## Errors

Every error has the shape `{ "detail": ..., "code": "...", "request_id": "..." }`. Switch on `code`. `detail` is a string, except for `validation_error`, where it is a list.

| Status | `code` | Suggested reaction |
|---|---|---|
| 404 | `analysis_not_found` | Expired or server restarted: offer to analyse again |
| 404 | `item_not_found`, `decision_not_found`, `contradiction_not_found` | Reload the analysis |
| 409 | `stale_revision` | Reload the analysis |
| 409 | `item_not_confirmed` | Explain that the item is still unclear |
| 409 | `too_many_answers` | Start a new analysis |
| 413 | `body_too_large` | Ask for a shorter brief |
| 422 | `validation_error` | Mark the field; briefs may have up to 20,000 characters |
| 429 | `rate_limited` | Wait `Retry-After` seconds |
| 502 | `provider_timeout`, `provider_error`, `provider_refused`, `provider_invalid_output` | Offer a retry and keep the text |
| 503 | `provider_not_configured`, `provider_busy`, `busy` | Offer a retry later |
| 500 | `internal_error` | Show `request_id` |

With a live model an analysis can take many seconds. Show progress, block double submits and allow cancelling with an `AbortController`.

Sessions expire after two hours and vanish when the server restarts. If you store the id for reloads, use `sessionStorage`: whoever has it can open the analysis.
