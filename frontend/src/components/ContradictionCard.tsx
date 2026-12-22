import { useState } from 'react'

import type { AnswerResult, ContradictionView } from '../types/api'
import { AlertTriangleIcon, SpinnerIcon } from './Icons'

interface ContradictionCardProps {
  conflict: ContradictionView
  isBusy: boolean
  onAnswer: (answer: string, contradictionId: string) => Promise<AnswerResult | null>
  onJumpToSpan: (sourceId: string, start: number, end: number) => void
}

export function ContradictionCard({
  conflict,
  isBusy,
  onAnswer,
  onJumpToSpan,
}: ContradictionCardProps) {
  const [draft, setDraft] = useState('')
  const [feedback, setFeedback] = useState<{ settled: boolean; reason: string } | null>(null)

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (!draft.trim()) return
    const result = await onAnswer(draft.trim(), conflict.id)
    if (result) {
      setFeedback({ settled: result.settled, reason: result.reason })
      if (result.settled) setDraft('')
    }
  }

  return (
    <article className="rounded-xl border border-rose-300 bg-rose-50/50 p-3.5">
      <div className="flex flex-wrap items-center gap-1.5">
        <span className="inline-flex items-center gap-1 rounded-full bg-rose-600 px-2 py-0.5 text-[10px] font-bold tracking-wide text-white uppercase">
          <AlertTriangleIcon className="h-3 w-3" />
          {conflict.rule_id} Conflict
        </span>
        <span className="text-xs font-semibold text-rose-950 capitalize">{conflict.subject}</span>
      </div>

      <p className="mt-2 text-xs leading-relaxed text-rose-950">{conflict.explanation}</p>

      <div className="mt-2.5 grid gap-2 sm:grid-cols-2">
        {conflict.statements.map((stmt, idx) => (
          <button
            key={`${stmt.source_id}-${stmt.start}-${idx}`}
            type="button"
            onClick={() => onJumpToSpan(stmt.source_id, stmt.start, stmt.end)}
            className="rounded-lg border border-rose-200 bg-white px-2.5 py-2 text-left transition hover:border-rose-400"
          >
            <div className="flex justify-between text-[10px] font-medium text-rose-700">
              <span>Statement {idx + 1}</span>
              <span className="font-mono">
                [{stmt.start}–{stmt.end}]
              </span>
            </div>
            <p className="mt-0.5 font-mono text-xs text-slate-900">“{stmt.quote}”</p>
          </button>
        ))}
      </div>

      <p className="mt-2.5 text-xs font-semibold text-[#1d1b3f]">{conflict.question}</p>

      {feedback && (
        <p
          className={`mt-2 rounded-lg px-2.5 py-1.5 text-xs ${
            feedback.settled
              ? 'bg-emerald-100 text-emerald-900'
              : 'bg-amber-100 text-amber-900'
          }`}
        >
          {feedback.reason}
        </p>
      )}

      <form onSubmit={submit} className="mt-2.5 flex flex-col gap-2 sm:flex-row">
        <input
          type="text"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          maxLength={2000}
          required
          placeholder="Record which statement the client confirmed…"
          className="flex-1 rounded-lg border-0 bg-white px-2.5 py-1.5 text-xs text-slate-900 ring-1 ring-rose-300 focus:ring-2 focus:ring-[#1d1b3f] focus:outline-none"
        />
        <button
          type="submit"
          disabled={isBusy || !draft.trim()}
          className="inline-flex shrink-0 items-center justify-center gap-1 rounded-lg bg-[#1d1b3f] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#2a2757] disabled:opacity-50"
        >
          {isBusy && <SpinnerIcon className="h-3 w-3" />}
          Resolve
        </button>
      </form>
    </article>
  )
}
