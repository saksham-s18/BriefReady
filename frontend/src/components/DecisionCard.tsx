import { useState } from 'react'

import { priorityBadge } from '../lib/format'
import type { AnswerResult, Decision } from '../types/api'
import { CheckCircleIcon, SpinnerIcon } from './Icons'

interface DecisionCardProps {
  decision: Decision
  isBusy: boolean
  onAnswer: (answer: string, decisionId: string) => Promise<AnswerResult | null>
  onJumpToSpan: (sourceId: string, start: number, end: number) => void
}

const STATUS_BADGE = {
  MISSING: 'bg-[#ffe4e6] text-[#9f1239]',
  UNCLEAR: 'bg-[#fef3c7] text-[#92400e]',
  RESOLVED: 'bg-[#dcfce7] text-[#065f46]',
  NOT_APPLICABLE: 'bg-slate-100 text-slate-500',
} as const

export function DecisionCard({ decision, isBusy, onAnswer, onJumpToSpan }: DecisionCardProps) {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState('')
  const [feedback, setFeedback] = useState<{ settled: boolean; reason: string } | null>(null)

  const pBadge = priorityBadge(decision.priority)

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (!draft.trim()) return
    const result = await onAnswer(draft.trim(), decision.id)
    if (result) {
      setFeedback({ settled: result.settled, reason: result.reason })
      if (result.settled) {
        setDraft('')
        setOpen(false)
      }
    }
  }

  return (
    <article
      className={`rounded-xl border bg-white p-3.5 ${
        decision.status === 'MISSING'
          ? 'border-rose-200'
          : decision.status === 'UNCLEAR'
            ? 'border-amber-200'
            : decision.status === 'RESOLVED'
              ? 'border-emerald-200/80'
              : 'border-slate-200 opacity-70'
      }`}
    >
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className={`rounded-full px-2 py-0.5 text-[10px] font-bold tracking-wide uppercase ${STATUS_BADGE[decision.status]}`}
          >
            {decision.status.replace('_', ' ')}
          </span>
          <span className="rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-slate-700">
            {decision.id}
          </span>
          {decision.status !== 'NOT_APPLICABLE' && (
            <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${pBadge.className}`}>
              {pBadge.label}
            </span>
          )}
        </div>
        <div className="flex flex-wrap gap-1">
          {decision.impacts.map((impact) => (
            <span
              key={impact}
              className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-medium text-indigo-700 capitalize"
            >
              {impact}
            </span>
          ))}
        </div>
      </div>

      <h4 className="mt-2 text-sm font-semibold text-[#1d1b3f]">{decision.name}</h4>
      <p className="mt-0.5 text-xs leading-relaxed text-slate-600">{decision.explanation}</p>

      {decision.evidence.length > 0 && (
        <div className="mt-2 space-y-1">
          {decision.evidence.map((ev, idx) => (
            <button
              key={`${ev.source_id}-${ev.start}-${idx}`}
              type="button"
              onClick={() => onJumpToSpan(ev.source_id, ev.start, ev.end)}
              className="block w-full rounded-lg bg-[#fbf8f3] px-2.5 py-1.5 text-left font-mono text-[11px] text-slate-700 ring-1 ring-slate-200/80 hover:bg-indigo-50/40"
            >
              “{ev.quote}” [{ev.start}–{ev.end}]
            </button>
          ))}
        </div>
      )}

      {decision.status !== 'NOT_APPLICABLE' && (
        <div className="mt-2.5 rounded-lg bg-slate-50 px-2.5 py-2 text-xs">
          <p className="font-medium text-slate-800">{decision.question}</p>
          <p className="mt-0.5 text-[11px] text-slate-500">
            Needed: {decision.resolution_condition}
          </p>
        </div>
      )}

      {feedback && (
        <p
          className={`mt-2 flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs ${
            feedback.settled
              ? 'bg-emerald-50 text-emerald-900'
              : 'bg-amber-50 text-amber-900'
          }`}
        >
          {feedback.settled && <CheckCircleIcon className="h-3.5 w-3.5 shrink-0" />}
          <span>{feedback.reason}</span>
        </p>
      )}

      {decision.status !== 'NOT_APPLICABLE' && (
        <div className="mt-2.5">
          {open ? (
            <form onSubmit={submit} className="space-y-2">
              <textarea
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                rows={2}
                maxLength={2000}
                required
                placeholder="Paste the client's exact reply (stored as a new freelancer-reported source)…"
                className="w-full rounded-lg border-0 bg-white px-2.5 py-1.5 text-xs text-slate-900 ring-1 ring-slate-300 focus:ring-2 focus:ring-[#1d1b3f] focus:outline-none"
              />
              <div className="flex items-center justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setOpen(false)}
                  className="rounded-lg px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-100"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={isBusy || !draft.trim()}
                  className="inline-flex items-center gap-1 rounded-lg bg-[#1d1b3f] px-3 py-1 text-xs font-semibold text-white hover:bg-[#2a2757] disabled:opacity-50"
                >
                  {isBusy && <SpinnerIcon className="h-3 w-3" />}
                  Record client answer
                </button>
              </div>
            </form>
          ) : (
            <button
              type="button"
              onClick={() => setOpen(true)}
              className="text-xs font-semibold text-[#1d1b3f] underline underline-offset-2 hover:text-indigo-700"
            >
              {decision.status === 'RESOLVED' ? 'Update client answer' : '+ Record client answer'}
            </button>
          )}
        </div>
      )}
    </article>
  )
}
