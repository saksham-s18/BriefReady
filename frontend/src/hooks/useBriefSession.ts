import { useCallback, useEffect, useRef, useState } from 'react'

import {
  ApiError,
  createAnalysis,
  deleteAnalysis,
  editItem,
  fetchBrief,
  fetchRules,
  fetchSamples,
  getAnalysis,
  recordAnswer,
  reviewItem,
} from '../lib/api'
import type {
  Analysis,
  AnswerResult,
  Brief,
  ProjectType,
  ReviewStatus,
  RulesCatalogueResponse,
  SampleBrief,
} from '../types/api'

const SESSION_KEY = 'briefready_active_analysis_id'

export interface Notice {
  id: number
  tone: 'success' | 'error' | 'info' | 'warning'
  message: string
}

export function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    switch (error.code) {
      case 'analysis_not_found':
        return 'This analysis expired or the server restarted. Paste your brief to analyse again.'
      case 'stale_revision':
        return 'This item changed since you loaded it. Refreshing the latest state — please review again.'
      case 'item_not_confirmed':
        return 'Only items confirmed by client evidence can be approved.'
      case 'too_many_answers':
        return 'Maximum number of answers reached for this analysis. Start a new brief.'
      case 'body_too_large':
        return 'The request is too large. Shorten the client brief and try again.'
      case 'rate_limited':
        return error.retryAfter
          ? `Too many analyses in a minute. Wait ${error.retryAfter}s and try again.`
          : 'Too many analyses in a minute. Please wait a moment and try again.'
      case 'provider_not_configured':
        return 'The configured LLM provider is missing BRIEFREADY_LLM_API_KEY in backend/.env.'
      case 'provider_timeout':
        return 'The AI provider took too long to respond. Your text is preserved — try again.'
      case 'provider_busy':
      case 'busy':
        return 'The server is busy right now. Wait a moment and retry.'
      case 'provider_refused':
        return 'The AI provider declined to process this request.'
      case 'provider_invalid_output':
        return 'The AI provider returned unusable JSON even after a repair retry. Try again.'
      case 'internal_error':
        return error.requestId
          ? `Unexpected server error (request ID: ${error.requestId}).`
          : 'Unexpected server error.'
      default:
        return error.message
    }
  }
  return error instanceof Error ? error.message : 'Something went wrong.'
}

function readSavedAnalysisId(): string | null {
  try {
    return window.sessionStorage.getItem(SESSION_KEY)
  } catch {
    return null
  }
}

export function useBriefSession() {
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [brief, setBrief] = useState<Brief | null>(null)
  const [samples, setSamples] = useState<SampleBrief[]>([])
  const [rules, setRules] = useState<RulesCatalogueResponse | null>(null)
  const [loadingSamples, setLoadingSamples] = useState(true)
  const [loadingRules, setLoadingRules] = useState(false)
  const [analyzing, setAnalyzing] = useState(false)
  const [restoring, setRestoring] = useState(() => readSavedAnalysisId() !== null)
  const [busyItemId, setBusyItemId] = useState<string | null>(null)
  const [busyAnswerKey, setBusyAnswerKey] = useState<string | null>(null)
  const [bulkApproving, setBulkApproving] = useState(false)
  const [error, setError] = useState<ApiError | Error | null>(null)
  const [notices, setNotices] = useState<Notice[]>([])

  const abortRef = useRef<AbortController | null>(null)
  const noticeCounter = useRef(0)

  const pushNotice = useCallback((tone: Notice['tone'], message: string) => {
    const id = ++noticeCounter.current
    setNotices((prev) => [...prev.slice(-3), { id, tone, message }])
    window.setTimeout(() => {
      setNotices((prev) => prev.filter((item) => item.id !== id))
    }, 4500)
  }, [])

  const dismissNotice = useCallback((id: number) => {
    setNotices((prev) => prev.filter((item) => item.id !== id))
  }, [])

  const syncBrief = useCallback(async (analysisId: string, signal?: AbortSignal) => {
    try {
      const nextBrief = await fetchBrief(analysisId, signal)
      setBrief(nextBrief)
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') return
      // Non-fatal; keep existing brief if refresh failed momentarily.
    }
  }, [])

  const applyAnalysis = useCallback(
    async (next: Analysis, signal?: AbortSignal) => {
      setAnalysis(next)
      try {
        window.sessionStorage.setItem(SESSION_KEY, next.analysis_id)
      } catch {
        // Ignore storage errors (private browsing restrictions).
      }
      await syncBrief(next.analysis_id, signal)
    },
    [syncBrief],
  )

  // Initial load: samples + restore analysis_id from sessionStorage if present.
  useEffect(() => {
    const controller = new AbortController()
    let active = true

    fetchSamples(controller.signal)
      .then((list) => {
        if (active) setSamples(list)
      })
      .catch(() => {
        // Handled gracefully when empty / backend offline.
      })
      .finally(() => {
        if (active) setLoadingSamples(false)
      })

    const savedId = readSavedAnalysisId()

    if (savedId) {
      getAnalysis(savedId, controller.signal)
        .then(async (restored) => {
          if (!active) return
          setAnalysis(restored)
          await syncBrief(restored.analysis_id, controller.signal)
        })
        .catch((err) => {
          if (!active || (err instanceof DOMException && err.name === 'AbortError')) return
          try {
            window.sessionStorage.removeItem(SESSION_KEY)
          } catch {
            // ignore
          }
          if (err instanceof ApiError && err.code !== 'analysis_not_found') {
            setError(err)
          }
        })
        .finally(() => {
          if (active) setRestoring(false)
        })
    }

    return () => {
      active = false
      controller.abort()
    }
  }, [syncBrief])

  const loadRules = useCallback(async () => {
    if (rules || loadingRules) return
    setLoadingRules(true)
    try {
      const catalogue = await fetchRules()
      setRules(catalogue)
    } catch (err) {
      pushNotice('error', describeApiError(err))
    } finally {
      setLoadingRules(false)
    }
  }, [rules, loadingRules, pushNotice])

  const reloadSamples = useCallback(async () => {
    setLoadingSamples(true)
    try {
      const list = await fetchSamples()
      setSamples(list)
    } catch {
      // Keep empty list.
    } finally {
      setLoadingSamples(false)
    }
  }, [])

  const analyze = useCallback(
    async (briefText: string, projectType: ProjectType | null): Promise<boolean> => {
      if (analyzing) return false
      abortRef.current?.abort()
      const controller = new AbortController()
      abortRef.current = controller
      setAnalyzing(true)
      setError(null)
      try {
        const result = await createAnalysis(briefText, projectType, controller.signal)
        await applyAnalysis(result, controller.signal)
        pushNotice('success', `Analysed ${result.items.length} requirement candidates.`)
        return true
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') {
          pushNotice('info', 'Analysis cancelled.')
          return false
        }
        setError(err instanceof Error ? err : new Error(describeApiError(err)))
        pushNotice('error', describeApiError(err))
        return false
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null
        }
        setAnalyzing(false)
      }
    },
    [analyzing, applyAnalysis, pushNotice],
  )

  const cancelAnalysis = useCallback(() => {
    abortRef.current?.abort()
  }, [])

  const refreshAnalysis = useCallback(async () => {
    if (!analysis) return
    setError(null)
    try {
      const fresh = await getAnalysis(analysis.analysis_id)
      await applyAnalysis(fresh)
      pushNotice('info', 'Synced latest state from backend.')
    } catch (err) {
      if (err instanceof ApiError && err.code === 'analysis_not_found') {
        setAnalysis(null)
        setBrief(null)
        try {
          window.sessionStorage.removeItem(SESSION_KEY)
        } catch {
          // ignore
        }
      }
      pushNotice('error', describeApiError(err))
    }
  }, [analysis, applyAnalysis, pushNotice])

  const review = useCallback(
    async (itemId: string, reviewStatus: ReviewStatus, revision: number, note?: string | null) => {
      if (!analysis) return false
      setBusyItemId(itemId)
      try {
        const updated = await reviewItem(analysis.analysis_id, itemId, {
          review_status: reviewStatus,
          revision,
          note,
        })
        await applyAnalysis(updated)
        const label =
          reviewStatus === 'APPROVED'
            ? 'Approved'
            : reviewStatus === 'REJECTED'
              ? 'Rejected'
              : reviewStatus === 'NEEDS_REVISION'
                ? 'Flagged for revision'
                : 'Reset to pending'
        pushNotice('success', `${label} · brief updated.`)
        return true
      } catch (err) {
        if (err instanceof ApiError && err.code === 'stale_revision') {
          await refreshAnalysis()
        }
        pushNotice('error', describeApiError(err))
        return false
      } finally {
        setBusyItemId(null)
      }
    },
    [analysis, applyAnalysis, pushNotice, refreshAnalysis],
  )

  const approveAllConfirmed = useCallback(async () => {
    if (!analysis || bulkApproving) return
    const targets = analysis.items.filter(
      (item) => item.classification === 'CONFIRMED' && item.review.status === 'PENDING',
    )
    if (targets.length === 0) return
    setBulkApproving(true)
    let latest = analysis
    let approved = 0
    try {
      for (const item of targets) {
        const current = latest.items.find((entry) => entry.id === item.id)
        if (!current || current.classification !== 'CONFIRMED') continue
        latest = await reviewItem(latest.analysis_id, current.id, {
          review_status: 'APPROVED',
          revision: current.revision,
        })
        approved += 1
      }
      await applyAnalysis(latest)
      pushNotice('success', `Approved ${approved} confirmed ${approved === 1 ? 'item' : 'items'}.`)
    } catch (err) {
      await applyAnalysis(latest)
      pushNotice('error', describeApiError(err))
    } finally {
      setBulkApproving(false)
    }
  }, [analysis, bulkApproving, applyAnalysis, pushNotice])

  const edit = useCallback(
    async (itemId: string, revision: number, title: string, description: string) => {
      if (!analysis) return false
      setBusyItemId(itemId)
      try {
        const updated = await editItem(analysis.analysis_id, itemId, {
          revision,
          title,
          description,
        })
        const nextItem = updated.items.find((entry) => entry.id === itemId)
        await applyAnalysis(updated)
        if (nextItem && nextItem.classification === 'UNCLEAR') {
          pushNotice(
            'warning',
            'Wording saved — firewall flagged the updated text as UNCLEAR. Any prior approval was revoked.',
          )
        } else {
          pushNotice('success', 'Wording updated and re-checked by the firewall.')
        }
        return true
      } catch (err) {
        if (err instanceof ApiError && err.code === 'stale_revision') {
          await refreshAnalysis()
        }
        pushNotice('error', describeApiError(err))
        return false
      } finally {
        setBusyItemId(null)
      }
    },
    [analysis, applyAnalysis, pushNotice, refreshAnalysis],
  )

  const answer = useCallback(
    async (
      answerText: string,
      target: { decision_id?: string | null; contradiction_id?: string | null },
    ): Promise<AnswerResult | null> => {
      if (!analysis) return null
      const key = target.decision_id ?? target.contradiction_id ?? 'answer'
      setBusyAnswerKey(key)
      try {
        const result = await recordAnswer(analysis.analysis_id, {
          answer: answerText,
          decision_id: target.decision_id,
          contradiction_id: target.contradiction_id,
        })
        await applyAnalysis(result.analysis)
        pushNotice(result.settled ? 'success' : 'warning', result.reason)
        return result
      } catch (err) {
        pushNotice('error', describeApiError(err))
        return null
      } finally {
        setBusyAnswerKey(null)
      }
    },
    [analysis, applyAnalysis, pushNotice],
  )

  const removeSession = useCallback(async () => {
    if (!analysis) return
    try {
      await deleteAnalysis(analysis.analysis_id)
      pushNotice('info', 'Analysis deleted from server memory.')
    } catch (err) {
      if (!(err instanceof ApiError && err.code === 'analysis_not_found')) {
        pushNotice('error', describeApiError(err))
      }
    } finally {
      setAnalysis(null)
      setBrief(null)
      setError(null)
      try {
        window.sessionStorage.removeItem(SESSION_KEY)
      } catch {
        // ignore
      }
    }
  }, [analysis, pushNotice])

  const startNew = useCallback(() => {
    setAnalysis(null)
    setBrief(null)
    setError(null)
    try {
      window.sessionStorage.removeItem(SESSION_KEY)
    } catch {
      // ignore
    }
  }, [])

  return {
    analysis,
    brief,
    samples,
    rules,
    loadingSamples,
    loadingRules,
    analyzing,
    restoring,
    busyItemId,
    busyAnswerKey,
    bulkApproving,
    error,
    notices,
    dismissNotice,
    pushNotice,
    clearError: () => setError(null),
    loadRules,
    reloadSamples,
    analyze,
    cancelAnalysis,
    refreshAnalysis,
    review,
    approveAllConfirmed,
    edit,
    answer,
    removeSession,
    startNew,
  }
}
