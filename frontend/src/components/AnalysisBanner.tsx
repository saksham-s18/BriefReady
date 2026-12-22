import { useEffect, useState } from 'react'

import {
  formatTimeRemaining,
  PROJECT_TYPE_LABELS,
  proposalSourceBadge,
  readinessStyle,
} from '../lib/format'
import type { Analysis } from '../types/api'
import { AlertTriangleIcon, RefreshIcon, ShieldCheckIcon, TrashIcon } from './Icons'

interface AnalysisBannerProps {
  analysis: Analysis
  onRefresh: () => void
  onDelete: () => void
  onJumpToSource: (sourceId: string, start: number, end: number) => void
}

export function AnalysisBanner({
  analysis,
  onRefresh,
  onDelete,
  onJumpToSource,
}: AnalysisBannerProps) {
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [, setTick] = useState(0)

  // Refresh the session countdown once every 30s.
  useEffect(() => {
    const id = window.setInterval(() => setTick((t) => t + 1), 30_000)
    return () => window.clearInterval(id)
  }, [])

  const rStyle = readinessStyle(analysis.readiness.state)
  const sourceBadge = proposalSourceBadge(analysis.meta)
  const debt = analysis.decision_debt
  const confirmedPending = analysis.items.filter(
    (item) => item.classification === 'CONFIRMED' && item.review.status === 'PENDING',
  ).length

  return (
    <div className="space-y-3">
      {/* Top readiness + metadata strip */}
      <div className={`rounded-2xl border p-4 shadow-sm ${rStyle.container}`}>
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-bold tracking-wide uppercase ${rStyle.badge}`}
              >
                <span className="h-1.5 w-1.5 rounded-full bg-current opacity-85" />
                {rStyle.label}
              </span>
              <span className="rounded-full bg-white/80 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700 ring-1 ring-slate-300/70">
                {analysis.project_type.value
                  ? `${PROJECT_TYPE_LABELS[analysis.project_type.value]} (${analysis.project_type.source.replace('_', ' ')})`
                  : 'Project type unknown'}
              </span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ${
                  sourceBadge.isOffline
                    ? 'bg-indigo-50 text-indigo-800 ring-indigo-200'
                    : 'bg-emerald-50 text-emerald-800 ring-emerald-200'
                }`}
                title={sourceBadge.detail}
              >
                <ShieldCheckIcon className="h-3 w-3" />
                {sourceBadge.label}
              </span>
            </div>

            <h2 className="mt-2 text-base font-semibold sm:text-lg">
              {analysis.readiness.summary}
            </h2>
            <p className="mt-0.5 text-sm opacity-90">{analysis.readiness.next_step}</p>
            {analysis.readiness.reasons.length > 0 && (
              <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs opacity-85">
                {analysis.readiness.reasons.map((reason) => (
                  <li key={reason} className="flex items-center gap-1.5">
                    <span className={`h-1.5 w-1.5 rounded-full ${rStyle.dot}`} />
                    <span>{reason}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {/* Decision debt counters + session actions */}
          <div className="flex flex-wrap items-center gap-2 lg:shrink-0 lg:flex-col lg:items-end">
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              <DebtPill label="Critical" value={debt.critical} tone="rose" />
              <DebtPill label="High" value={debt.high} tone="amber" />
              <DebtPill label="Medium" value={debt.medium} tone="indigo" />
              <DebtPill label="Resolved" value={`${debt.resolved}/${debt.total}`} tone="emerald" />
              {confirmedPending > 0 && (
                <DebtPill label="To approve" value={confirmedPending} tone="slate" />
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-600">
              <span>{analysis.meta.duration_ms} ms</span>
              {analysis.meta.usage.total_tokens > 0 && (
                <span>· {analysis.meta.usage.total_tokens.toLocaleString()} tokens</span>
              )}
              {analysis.meta.rejected_proposals > 0 && (
                <span className="font-medium text-amber-800">
                  · {analysis.meta.rejected_proposals} malformed dropped
                </span>
              )}
              <span>· {formatTimeRemaining(analysis.expires_at)}</span>

              <button
                type="button"
                onClick={onRefresh}
                className="inline-flex items-center gap-1 rounded-lg bg-white/85 px-2 py-1 text-xs font-medium text-slate-700 ring-1 ring-slate-300/80 transition hover:bg-white"
              >
                <RefreshIcon className="h-3 w-3" />
                Sync
              </button>

              {confirmDelete ? (
                <div className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-2 py-1 text-xs font-semibold text-white">
                  <span>Delete?</span>
                  <button
                    type="button"
                    onClick={onDelete}
                    className="rounded bg-white/20 px-1.5 hover:bg-white/30"
                  >
                    Yes
                  </button>
                  <button
                    type="button"
                    onClick={() => setConfirmDelete(false)}
                    className="rounded px-1 hover:bg-white/15"
                  >
                    No
                  </button>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => setConfirmDelete(true)}
                  className="inline-flex items-center gap-1 rounded-lg bg-white/85 px-2 py-1 text-xs font-medium text-rose-700 ring-1 ring-rose-200 transition hover:bg-rose-50"
                >
                  <TrashIcon className="h-3 w-3" />
                  Forget
                </button>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Prompt injection warning banner */}
      {analysis.warnings.length > 0 && (
        <div
          role="alert"
          className="rounded-xl border border-rose-300 bg-rose-50 px-4 py-3 text-sm text-rose-950"
        >
          <div className="flex items-start gap-2.5">
            <AlertTriangleIcon className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
            <div className="flex-1">
              <p className="font-semibold">
                Possible prompt injection detected ({analysis.warnings.length})
              </p>
              <p className="mt-0.5 text-xs text-rose-900">
                Text addressed to an AI was ignored as evidence. Final statuses always come from
                deterministic backend rules.
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {analysis.warnings.map((warning, idx) => (
                  <button
                    key={`${warning.evidence.start}-${idx}`}
                    type="button"
                    onClick={() =>
                      onJumpToSource(
                        warning.evidence.source_id,
                        warning.evidence.start,
                        warning.evidence.end,
                      )
                    }
                    className="rounded-lg bg-white px-2.5 py-1 font-mono text-xs text-rose-800 ring-1 ring-rose-300 hover:bg-rose-100"
                  >
                    “{warning.evidence.quote.slice(0, 72)}
                    {warning.evidence.quote.length > 72 ? '…' : ''}” [{warning.evidence.start}–
                    {warning.evidence.end}]
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

function DebtPill({
  label,
  value,
  tone,
}: {
  label: string
  value: number | string
  tone: 'rose' | 'amber' | 'indigo' | 'emerald' | 'slate'
}) {
  const styles = {
    rose: 'bg-rose-100 text-rose-900 ring-rose-200',
    amber: 'bg-amber-100 text-amber-900 ring-amber-200',
    indigo: 'bg-indigo-100 text-indigo-900 ring-indigo-200',
    emerald: 'bg-emerald-100 text-emerald-900 ring-emerald-200',
    slate: 'bg-white text-slate-800 ring-slate-300',
  }
  return (
    <span className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 ring-1 ${styles[tone]}`}>
      <span className="font-bold tabular-nums">{value}</span>
      <span className="text-[11px] opacity-85">{label}</span>
    </span>
  )
}
