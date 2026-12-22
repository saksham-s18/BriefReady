import { useCallback, useEffect, useRef, useState } from 'react'

import {
  ApiError,
  changeProjectType,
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
import { forgetSentQuestions } from '../lib/format'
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
const TEXT_KEY = 'briefready_last_text'
const SAMPLE_ATTEMPTS = 5

export interface AnswerTarget {
  decision_id?: string | null
  contradiction_id?: string | null
  item_id?: string | null
}

export interface Notice {
  id: number
  tone: 'success' | 'error' | 'info' | 'warning'
  message: string
}

export function describeApiError(error: unknown): string {
  if (error instanceof ApiError) {
    switch (error.code) {
      case 'analysis_not_found':
        return 'This review is no longer on the server. Your message is still here, so you can check it again.'
      case 'stale_revision':
        return 'This item changed in the meantime. The latest version is now shown.'
      case 'item_not_confirmed':
        return 'Only items backed by the client’s words can be approved.'
      case 'item_not_asked':
        return 'This item no longer has an open question.'
      case 'too_many_answers':
        return 'This review has reached its limit of 50 answers. Start a new brief to continue.'
      case 'body_too_large':
        return 'The message is too long. Shorten it and try again.'
      case 'rate_limited':
        return error.retryAfter
          ? `Too many messages in one minute. Try again in ${error.retryAfter} seconds.`
          : 'Too many messages in one minute. Try again shortly.'
      case 'provider_not_configured':
        return 'The AI model is not set up on this server. The site owner needs to add its key.'
      case 'provider_timeout':
        return 'The AI model took too long. Try again.'
      case 'provider_busy':
      case 'busy':
        return 'The server is busy. Try again in a moment.'
      case 'provider_refused':
        return 'The AI model declined to read this message.'
      case 'provider_invalid_output':
        return 'The AI model’s answer was unusable. Try again.'
      case 'internal_error':
        return error.requestId
          ? `Something failed on the server. Try again. Reference: ${error.requestId}`
          : 'Something failed on the server. Try again.'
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

function readLastText(): string {
  try {
    return window.sessionStorage.getItem(TEXT_KEY) ?? ''
  } catch {
    return ''
  }
}

export function useBriefSession() {
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [brief, setBrief] = useState<Brief | null>(null)
  const [samples, setSamples] = useState<SampleBrief[]>([])
  const [rules, setRules] = useState<RulesCatalogueResponse | null>(null)
  const [lastText, setLastText] = useState(readLastText)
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
    setNotices([{ id, tone, message }]) // only the latest, so it never covers the page
    window.setTimeout(() => {
      setNotices((prev) => prev.filter((item) => item.id !== id))
    }, 4500)
  }, [])

  const dismissNotice = useCallback((id: number) => {
    setNotices((prev) => prev.filter((item) => item.id !== id))
  }, [])

  const forgetSession = useCallback(() => {
    setAnalysis(null)
    setBrief(null)
    forgetSentQuestions()
    try {
      window.sessionStorage.removeItem(SESSION_KEY)
    } catch {
      // ignore
    }
  }, [])

  const forgetText = useCallback(() => {
    setLastText('')
    try {
      window.sessionStorage.removeItem(TEXT_KEY)
    } catch {
      // ignore
    }
  }, [])

  /** When the server has lost the review, go back to the start page with the text filled in. */
  const reportFailure = useCallback(
    (err: unknown) => {
      if (err instanceof ApiError && err.code === 'analysis_not_found') {
        forgetSession()
        setError(err)
      } else {
        pushNotice('error', describeApiError(err))
      }
    },
    [forgetSession, pushNotice],
  )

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

    // A sleeping server can need up to a minute to start, so keep trying quietly.
    const loadSamples = async (attempt = 1): Promise<void> => {
      try {
        const list = await fetchSamples(controller.signal)
        if (active) setSamples(list)
      } catch {
        if (!active || attempt === SAMPLE_ATTEMPTS) return
        await new Promise((resolve) => window.setTimeout(resolve, attempt * 3000))
        if (active) await loadSamples(attempt + 1)
      }
    }
    void loadSamples()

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
          if (err instanceof Error) setError(err)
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

  const analyze = useCallback(
    async (briefText: string, projectType: ProjectType | null): Promise<boolean> => {
      if (analyzing) return false
      abortRef.current?.abort()
      const controller = new AbortController()
      abortRef.current = controller
      setAnalyzing(true)
      setError(null)
      setLastText(briefText)
      try {
        window.sessionStorage.setItem(TEXT_KEY, briefText)
      } catch {
        // Storage can be blocked; the text is then only kept in memory.
      }
      try {
        const result = await createAnalysis(briefText, projectType, controller.signal)
        await applyAnalysis(result, controller.signal)
        return true
      } catch (err) {
        if (err instanceof DOMException && err.name === 'AbortError') {
          return false
        }
        setError(err instanceof Error ? err : new Error(describeApiError(err)))
        return false
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null
        }
        setAnalyzing(false)
      }
    },
    [analyzing, applyAnalysis],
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
    } catch (err) {
      if (err instanceof ApiError && err.code === 'analysis_not_found') {
        reportFailure(err)
        return
      }
      pushNotice('error', describeApiError(err))
    }
  }, [analysis, applyAnalysis, pushNotice, reportFailure])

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
            ? 'Approved.'
            : reviewStatus === 'REJECTED'
              ? 'Left out of the brief.'
              : reviewStatus === 'NEEDS_REVISION'
                ? 'Marked for rewording.'
                : 'Undone.'
        pushNotice('success', label)
        return true
      } catch (err) {
        if (err instanceof ApiError && err.code === 'stale_revision') {
          await refreshAnalysis()
        }
        reportFailure(err)
        return false
      } finally {
        setBusyItemId(null)
      }
    },
    [analysis, applyAnalysis, pushNotice, refreshAnalysis, reportFailure],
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
      pushNotice('success', `Approved ${approved} ${approved === 1 ? 'item' : 'items'}.`)
    } catch (err) {
      if (approved > 0) await applyAnalysis(latest)
      reportFailure(err)
    } finally {
      setBulkApproving(false)
    }
  }, [analysis, bulkApproving, applyAnalysis, pushNotice, reportFailure])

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
            'Saved, but the client’s words don’t support this wording, so it is now unclear.',
          )
        } else {
          pushNotice('success', 'Saved. The client’s words support this wording.')
        }
        return true
      } catch (err) {
        if (err instanceof ApiError && err.code === 'stale_revision') {
          await refreshAnalysis()
        }
        reportFailure(err)
        return false
      } finally {
        setBusyItemId(null)
      }
    },
    [analysis, applyAnalysis, pushNotice, refreshAnalysis, reportFailure],
  )

  const answer = useCallback(
    async (
      answerText: string,
      target: AnswerTarget,
      options: { quiet?: boolean } = {},
    ): Promise<AnswerResult | null> => {
      if (!analysis) return null
      const key = target.decision_id ?? target.contradiction_id ?? target.item_id ?? 'answer'
      setBusyAnswerKey(key)
      try {
        const result = await recordAnswer(analysis.analysis_id, {
          answer: answerText,
          decision_id: target.decision_id,
          contradiction_id: target.contradiction_id,
          item_id: target.item_id,
        })
        await applyAnalysis(result.analysis)
        if (result.settled && !options.quiet)
          pushNotice('success', 'Saved. That question is settled.')
        return result
      } catch (err) {
        reportFailure(err)
        return null
      } finally {
        setBusyAnswerKey(null)
      }
    },
    [analysis, applyAnalysis, pushNotice, reportFailure],
  )

  const changeType = useCallback(
    async (projectType: ProjectType) => {
      if (!analysis) return
      try {
        await applyAnalysis(await changeProjectType(analysis.analysis_id, projectType))
        pushNotice('success', 'Project type changed. The questions are updated.')
      } catch (err) {
        reportFailure(err)
      }
    },
    [analysis, applyAnalysis, pushNotice, reportFailure],
  )

  const removeSession = useCallback(async () => {
    if (!analysis) return
    try {
      await deleteAnalysis(analysis.analysis_id)
      pushNotice('info', 'Deleted.')
    } catch (err) {
      if (!(err instanceof ApiError && err.code === 'analysis_not_found')) {
        pushNotice('error', describeApiError(err))
      }
    } finally {
      forgetSession()
      forgetText()
      setError(null)
    }
  }, [analysis, forgetSession, forgetText, pushNotice])

  const startNew = useCallback(() => {
    forgetSession()
    forgetText()
    setError(null)
  }, [forgetSession, forgetText])

  return {
    analysis,
    brief,
    samples,
    rules,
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
    lastText,
    loadRules,
    analyze,
    cancelAnalysis,
    review,
    approveAllConfirmed,
    edit,
    answer,
    changeType,
    removeSession,
    startNew,
  }
}
