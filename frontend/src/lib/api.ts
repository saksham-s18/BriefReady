/**
 * Typed client for the BriefReady backend API.
 *
 * The frontend never holds secrets or calls an LLM directly; it only communicates with
 * the configured public backend base URL (`VITE_API_BASE_URL`).
 */

import type {
  Analysis,
  AnswerResult,
  Brief,
  ProjectType,
  ReviewStatus,
  RulesCatalogueResponse,
  SampleBrief,
} from '../types/api'

// In production the backend serves this page, so the API is on the same origin.
const DEFAULT_API_BASE_URL = import.meta.env.DEV ? 'http://localhost:8000' : ''

export const API_BASE_URL: string = (
  import.meta.env.VITE_API_BASE_URL?.trim() || DEFAULT_API_BASE_URL
).replace(/\/+$/, '')

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string | null
  readonly retryAfter: number | null
  readonly detail: unknown

  constructor(
    status: number,
    code: string,
    message: string,
    requestId: string | null = null,
    retryAfter: number | null = null,
    detail: unknown = null,
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.requestId = requestId
    this.retryAfter = retryAfter
    this.detail = detail
  }
}

function formatDetail(detail: unknown): string {
  if (typeof detail === 'string' && detail.trim()) return detail
  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0] as { loc?: unknown[]; msg?: string }
    const field = Array.isArray(first?.loc) ? String(first.loc[first.loc.length - 1] ?? '') : ''
    if (first?.msg) {
      return field && field !== 'body' ? `${field}: ${first.msg}` : first.msg
    }
  }
  return 'Request failed. Please check your input and try again.'
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  signal?: AbortSignal,
): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
  }

  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw error
    }
    throw new ApiError(
      0,
      'network_error',
      'Can’t reach the server. Check your connection and try again.',
    )
  }

  if (response.status === 204) {
    return undefined as T
  }

  const requestIdHeader = response.headers.get('X-Request-ID')
  const retryAfterRaw = Number(response.headers.get('Retry-After'))
  const retryAfter = Number.isFinite(retryAfterRaw) && retryAfterRaw > 0 ? retryAfterRaw : null

  let payload: Record<string, unknown> | null = null
  try {
    payload = (await response.json()) as Record<string, unknown>
  } catch {
    if (!response.ok) {
      throw new ApiError(
        response.status,
        'http_error',
        `Server returned HTTP ${response.status}`,
        requestIdHeader,
        retryAfter,
      )
    }
  }

  if (!response.ok) {
    const code = typeof payload?.code === 'string' ? payload.code : `http_${response.status}`
    const requestId = typeof payload?.request_id === 'string' ? payload.request_id : requestIdHeader
    throw new ApiError(
      response.status,
      code,
      formatDetail(payload?.detail),
      requestId,
      retryAfter,
      payload?.detail,
    )
  }

  return payload as unknown as T
}

export async function fetchSamples(signal?: AbortSignal): Promise<SampleBrief[]> {
  const data = await request<{ samples: SampleBrief[] }>(
    'GET',
    '/api/v1/samples',
    undefined,
    signal,
  )
  return data.samples
}

export function fetchRules(signal?: AbortSignal): Promise<RulesCatalogueResponse> {
  return request<RulesCatalogueResponse>('GET', '/api/v1/rules', undefined, signal)
}

export function createAnalysis(
  brief: string,
  projectType: ProjectType | null,
  signal?: AbortSignal,
): Promise<Analysis> {
  const body = projectType ? { brief, project_type: projectType } : { brief }
  return request<Analysis>('POST', '/api/v1/analyses', body, signal)
}

export function getAnalysis(analysisId: string, signal?: AbortSignal): Promise<Analysis> {
  return request<Analysis>(
    'GET',
    `/api/v1/analyses/${encodeURIComponent(analysisId)}`,
    undefined,
    signal,
  )
}

export function deleteAnalysis(analysisId: string, signal?: AbortSignal): Promise<void> {
  return request<void>(
    'DELETE',
    `/api/v1/analyses/${encodeURIComponent(analysisId)}`,
    undefined,
    signal,
  )
}

export function reviewItem(
  analysisId: string,
  itemId: string,
  payload: { review_status: ReviewStatus; revision: number; note?: string | null },
  signal?: AbortSignal,
): Promise<Analysis> {
  const body: Record<string, unknown> = {
    review_status: payload.review_status,
    revision: payload.revision,
  }
  if (payload.note && payload.note.trim()) {
    body.note = payload.note.trim()
  }
  return request<Analysis>(
    'POST',
    `/api/v1/analyses/${encodeURIComponent(analysisId)}/items/${encodeURIComponent(itemId)}/review`,
    body,
    signal,
  )
}

export function editItem(
  analysisId: string,
  itemId: string,
  payload: { revision: number; title?: string; description?: string },
  signal?: AbortSignal,
): Promise<Analysis> {
  const body: Record<string, unknown> = { revision: payload.revision }
  if (payload.title !== undefined) body.title = payload.title
  if (payload.description !== undefined) body.description = payload.description
  return request<Analysis>(
    'PATCH',
    `/api/v1/analyses/${encodeURIComponent(analysisId)}/items/${encodeURIComponent(itemId)}`,
    body,
    signal,
  )
}

export function changeProjectType(analysisId: string, projectType: ProjectType): Promise<Analysis> {
  return request<Analysis>('PATCH', `/api/v1/analyses/${encodeURIComponent(analysisId)}`, {
    project_type: projectType,
  })
}

export function recordAnswer(
  analysisId: string,
  payload: {
    answer: string
    decision_id?: string | null
    contradiction_id?: string | null
    item_id?: string | null
  },
  signal?: AbortSignal,
): Promise<AnswerResult> {
  const body: Record<string, unknown> = { answer: payload.answer }
  if (payload.decision_id) body.decision_id = payload.decision_id
  if (payload.contradiction_id) body.contradiction_id = payload.contradiction_id
  if (payload.item_id) body.item_id = payload.item_id
  return request<AnswerResult>(
    'POST',
    `/api/v1/analyses/${encodeURIComponent(analysisId)}/answers`,
    body,
    signal,
  )
}

export function fetchBrief(analysisId: string, signal?: AbortSignal): Promise<Brief> {
  return request<Brief>(
    'GET',
    `/api/v1/analyses/${encodeURIComponent(analysisId)}/brief`,
    undefined,
    signal,
  )
}
