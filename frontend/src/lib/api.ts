/**
 * Thin client for the BriefReady backend.
 *
 * The frontend never holds secrets: it only knows the public base URL of the
 * backend. All LLM calls (in later milestones) happen server-side.
 */

const DEFAULT_API_BASE_URL = 'http://localhost:8000'

export const API_BASE_URL: string = (
  import.meta.env.VITE_API_BASE_URL?.trim() || DEFAULT_API_BASE_URL
).replace(/\/+$/, '')

export interface HealthResponse {
  status: 'ok'
  service: string
  version: string
  environment: string
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse> {
  const response = await fetch(`${API_BASE_URL}/health`, {
    headers: { Accept: 'application/json' },
    signal,
  })
  if (!response.ok) {
    throw new Error(`Health check failed with HTTP ${response.status}`)
  }
  return (await response.json()) as HealthResponse
}
