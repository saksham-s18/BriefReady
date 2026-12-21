import { useCallback, useEffect, useState } from 'react'

import { fetchHealth, type HealthResponse } from '../lib/api'

const HEALTH_TIMEOUT_MS = 5000

export type ApiHealthState =
  | { status: 'checking' }
  | { status: 'online'; data: HealthResponse }
  | { status: 'offline'; error: string }

/** Checks the backend `/health` endpoint on mount and on demand. */
export function useApiHealth() {
  const [state, setState] = useState<ApiHealthState>({ status: 'checking' })
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let cancelled = false
    const controller = new AbortController()
    const timeout = window.setTimeout(() => controller.abort(), HEALTH_TIMEOUT_MS)

    fetchHealth(controller.signal)
      .then((data) => {
        if (!cancelled) setState({ status: 'online', data })
      })
      .catch((error: unknown) => {
        if (cancelled) return
        const message =
          error instanceof DOMException && error.name === 'AbortError'
            ? 'Request timed out'
            : error instanceof Error
              ? error.message
              : 'Unknown error'
        setState({ status: 'offline', error: message })
      })
      .finally(() => window.clearTimeout(timeout))

    return () => {
      cancelled = true
      window.clearTimeout(timeout)
      controller.abort()
    }
  }, [attempt])

  const retry = useCallback(() => {
    setState({ status: 'checking' })
    setAttempt((n) => n + 1)
  }, [])

  return { state, retry }
}
