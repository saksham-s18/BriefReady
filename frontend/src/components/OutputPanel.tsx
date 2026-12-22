import { useState } from 'react'

import {
  copyToClipboard,
  downloadMarkdownFile,
  formatQuestionsEmail,
  formatQuestionsText,
  priorityBadge,
  PROJECT_TYPE_LABELS,
  sourceLabel,
} from '../lib/format'
import type { Analysis, AnswerResult, Brief, BriefEntry, OpenEntry, Question } from '../types/api'
import {
  CheckCircleIcon,
  CopyIcon,
  DownloadIcon,
  EditIcon,
  MailIcon,
  PrinterIcon,
  SpinnerIcon,
} from './Icons'

interface OutputPanelProps {
  analysis: Analysis
  brief: Brief | null
  busyAnswerKey: string | null
  onJumpToItem: (itemId: string) => void
  onAnswer: (
    answer: string,
    target: { decision_id?: string | null; contradiction_id?: string | null },
  ) => Promise<AnswerResult | null>
  onNotify: (tone: 'success' | 'error' | 'info' | 'warning', message: string) => void
}

export function OutputPanel({
  analysis,
  brief,
  busyAnswerKey,
  onJumpToItem,
  onAnswer,
  onNotify,
}: OutputPanelProps) {
  const [activeTab, setActiveTab] = useState<'brief' | 'questions'>('brief')
  const [editMode, setEditMode] = useState(false)
  const [draftState, setDraftState] = useState<{ analysisId: string; markdown: string } | null>(
    null,
  )

  const isDirty = Boolean(draftState && draftState.analysisId === analysis.analysis_id)
  const currentMarkdown = isDirty ? draftState!.markdown : brief?.markdown ?? ''

  const projectTypeLabel = analysis.project_type.value
    ? PROJECT_TYPE_LABELS[analysis.project_type.value]
    : 'project'

  const pendingConfirmed = analysis.items.filter(
    (item) => item.classification === 'CONFIRMED' && item.review.status === 'PENDING',
  ).length

  async function handleCopyBrief() {
    if (!currentMarkdown) return
    const ok = await copyToClipboard(currentMarkdown)
    onNotify(ok ? 'success' : 'error', ok ? 'Brief copied as Markdown.' : 'Could not copy brief.')
  }

  function handleDownloadBrief() {
    if (!currentMarkdown) return
    downloadMarkdownFile(`briefready-scope-${analysis.analysis_id.slice(0, 8)}.md`, currentMarkdown)
    onNotify('success', 'Downloaded brief Markdown file.')
  }

  async function handleCopyQuestions() {
    const ok = await copyToClipboard(formatQuestionsText(analysis.questions))
    onNotify(
      ok ? 'success' : 'error',
      ok ? 'Prioritised questions copied.' : 'Could not copy questions.',
    )
  }

  async function handleCopyEmail() {
    const ok = await copyToClipboard(formatQuestionsEmail(analysis.questions, projectTypeLabel))
    onNotify(
      ok ? 'success' : 'error',
      ok ? 'Client email draft copied to clipboard.' : 'Could not copy email draft.',
    )
  }

  return (
    <section className="print-only-full flex flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm lg:sticky lg:top-[76px] lg:max-h-[calc(100vh-100px)]">
      {/* Header tabs + primary actions (always visible above the fold) */}
      <div className="no-print shrink-0 space-y-2.5 border-b border-slate-100 bg-[#fbf8f3]/70 px-4 py-3">
        <div className="flex gap-1.5 rounded-xl bg-slate-200/70 p-1">
          <button
            type="button"
            onClick={() => setActiveTab('brief')}
            className={`flex-1 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              activeTab === 'brief'
                ? 'bg-white text-[#1d1b3f] shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Evidence-gated brief
          </button>
          <button
            type="button"
            onClick={() => setActiveTab('questions')}
            className={`flex-1 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              activeTab === 'questions'
                ? 'bg-white text-[#1d1b3f] shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Questions ({analysis.questions.length})
          </button>
        </div>

        {activeTab === 'brief' ? (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={!brief}
              onClick={handleCopyBrief}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#1d1b3f] px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-[#2a2757] disabled:opacity-50"
            >
              <CopyIcon className="h-3.5 w-3.5" />
              Copy brief
            </button>
            <button
              type="button"
              disabled={!brief}
              onClick={handleDownloadBrief}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-white px-3 py-1.5 text-xs font-semibold text-[#1d1b3f] ring-1 ring-slate-300 transition hover:bg-slate-50 disabled:opacity-50"
              title="Download Markdown file"
            >
              <DownloadIcon className="h-3.5 w-3.5" />
              .md
            </button>
            <button
              type="button"
              disabled={!brief}
              onClick={() => window.print()}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-white px-2.5 py-1.5 text-xs font-semibold text-[#1d1b3f] ring-1 ring-slate-300 transition hover:bg-slate-50 disabled:opacity-50"
              title="Print or Save as PDF"
            >
              <PrinterIcon className="h-3.5 w-3.5" />
            </button>
          </div>
        ) : (
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={analysis.questions.length === 0}
              onClick={handleCopyQuestions}
              className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#1d1b3f] px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-[#2a2757] disabled:opacity-50"
            >
              <CopyIcon className="h-3.5 w-3.5" />
              Copy questions
            </button>
            <button
              type="button"
              disabled={analysis.questions.length === 0}
              onClick={handleCopyEmail}
              className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-[#f2b949] px-3 py-1.5 text-xs font-semibold text-[#1d1b3f] shadow-sm transition hover:bg-[#e5aa35] disabled:opacity-50"
              title="Copy a ready-to-send client email draft"
            >
              <MailIcon className="h-3.5 w-3.5" />
              Copy email draft
            </button>
            {analysis.questions.length > 0 && (
              <a
                href={`https://mail.google.com/mail/?view=cm&fs=1&su=${encodeURIComponent(`Quick questions to finalize your ${projectTypeLabel.toLowerCase()} scope`)}&body=${encodeURIComponent(formatQuestionsEmail(analysis.questions, projectTypeLabel))}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center justify-center rounded-xl bg-white px-2.5 py-1.5 text-xs font-semibold text-[#1d1b3f] ring-1 ring-slate-300 transition hover:bg-slate-50"
                title="Compose this email draft in Gmail (new tab)"
              >
                Open Gmail
              </a>
            )}
          </div>
        )}
      </div>

      {/* Tab body */}
      <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto p-4">
        {activeTab === 'brief' ? (
          !brief ? (
            <div className="flex items-center justify-center gap-2 py-12 text-xs text-slate-500">
              <SpinnerIcon className="h-4 w-4" />
              Compiling brief from backend…
            </div>
          ) : (
            <div className="space-y-4">
              {/* Export gate notice */}
              <div
                className={`rounded-xl border px-3 py-2.5 text-xs ${
                  brief.is_final
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-950'
                    : 'border-amber-200 bg-[#fff9ec] text-amber-950'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold tracking-wide uppercase">
                    {brief.is_final ? 'Final brief unlocked' : 'Draft brief'}
                  </span>
                  <button
                    type="button"
                    onClick={() => setEditMode((prev) => !prev)}
                    className="no-print inline-flex items-center gap-1 rounded-md bg-white px-2 py-0.5 text-[11px] font-semibold text-[#1d1b3f] ring-1 ring-slate-300 hover:bg-slate-50"
                  >
                    <EditIcon className="h-3 w-3" />
                    {editMode ? 'Structured view' : 'Edit Markdown'}
                  </button>
                </div>
                <p className="mt-1 opacity-90">
                  {brief.is_final
                    ? 'Every confirmed quote is approved and no blocking decisions remain.'
                    : pendingConfirmed > 0
                      ? `${pendingConfirmed} confirmed ${pendingConfirmed === 1 ? 'item is' : 'items are'} still awaiting your approval before entering the agreed section.`
                      : 'Only items that are both backend-confirmed AND approved by you appear as agreed.'}
                </p>
              </div>

              {editMode ? (
                <div className="space-y-2">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className={isDirty ? 'font-semibold text-amber-800' : 'text-slate-500'}>
                      {isDirty
                        ? 'HUMAN EDIT · Local changes active (won’t overwrite until reset)'
                        : 'Synced with backend compiler'}
                    </span>
                    {isDirty && (
                      <button
                        type="button"
                        onClick={() => setDraftState(null)}
                        className="font-semibold text-[#1d1b3f] underline"
                      >
                        Reset to compiled brief
                      </button>
                    )}
                  </div>
                  <textarea
                    value={currentMarkdown}
                    onChange={(event) =>
                      setDraftState({
                        analysisId: analysis.analysis_id,
                        markdown: event.target.value,
                      })
                    }
                    rows={18}
                    className="w-full rounded-xl border-0 bg-[#fbf8f3] p-3 font-mono text-xs leading-relaxed text-slate-900 ring-1 ring-slate-300 focus:bg-white focus:ring-2 focus:ring-[#1d1b3f] focus:outline-none"
                  />
                </div>
              ) : (
                <div className="space-y-4">
                  {/* Confirmed section */}
                  <BriefSection
                    title="Confirmed by the client"
                    tone="emerald"
                    emptyText="Nothing agreed yet. Approve CONFIRMED items in the review column."
                  >
                    {brief.confirmed.map((entry) => (
                      <BriefRow
                        key={entry.item_id}
                        entry={entry}
                        onClick={() => onJumpToItem(entry.item_id)}
                      />
                    ))}
                  </BriefSection>

                  {/* Excluded section */}
                  {brief.excluded.length > 0 && (
                    <BriefSection title="Not included (explicit exclusions)" tone="rose">
                      {brief.excluded.map((entry) => (
                        <BriefRow
                          key={entry.item_id}
                          entry={entry}
                          onClick={() => onJumpToItem(entry.item_id)}
                        />
                      ))}
                    </BriefSection>
                  )}

                  {/* To be confirmed section */}
                  {brief.to_be_confirmed.length > 0 && (
                    <BriefSection title="To be confirmed" tone="amber">
                      {brief.to_be_confirmed.map((entry) => (
                        <OpenBriefRow
                          key={entry.item_id}
                          entry={entry}
                          onClick={() => onJumpToItem(entry.item_id)}
                        />
                      ))}
                    </BriefSection>
                  )}

                  {/* Contradictions summary */}
                  {brief.contradictions.length > 0 && (
                    <BriefSection title="Open contradictions" tone="rose">
                      {brief.contradictions.map((conflict) => (
                        <li
                          key={conflict.id}
                          className="rounded-lg border border-rose-200 bg-rose-50/60 px-2.5 py-2 text-xs text-rose-950"
                        >
                          {conflict.explanation}
                        </li>
                      ))}
                    </BriefSection>
                  )}
                </div>
              )}
            </div>
          )
        ) : (
          <div className="space-y-3">
            {analysis.questions.length === 0 ? (
              <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-8 text-center text-xs text-emerald-900">
                <CheckCircleIcon className="mx-auto mb-2 h-6 w-6 text-emerald-600" />
                No open questions remain! Review any remaining confirmed items to finalise.
              </div>
            ) : (
              analysis.questions.map((question) => (
                <QuestionCard
                  key={question.id}
                  question={question}
                  isBusy={
                    busyAnswerKey !== null &&
                    (busyAnswerKey === question.decision_id ||
                      busyAnswerKey === question.contradiction_id)
                  }
                  onAnswer={onAnswer}
                />
              ))
            )}
          </div>
        )}
      </div>
    </section>
  )
}

function BriefSection({
  title,
  tone,
  emptyText,
  children,
}: {
  title: string
  tone: 'emerald' | 'amber' | 'rose'
  emptyText?: string
  children: React.ReactNode
}) {
  const color = {
    emerald: 'text-emerald-800',
    amber: 'text-amber-900',
    rose: 'text-rose-800',
  }[tone]

  const hasChildren = Array.isArray(children) ? children.length > 0 : Boolean(children)

  return (
    <div>
      <h4 className={`text-[11px] font-bold tracking-wider uppercase ${color}`}>{title}</h4>
      {hasChildren ? (
        <ul className="mt-2 space-y-2">{children}</ul>
      ) : (
        emptyText && (
          <p className="mt-1.5 rounded-lg border border-dashed border-slate-200 px-3 py-2 text-xs text-slate-500">
            {emptyText}
          </p>
        )
      )}
    </div>
  )
}

function BriefRow({ entry, onClick }: { entry: BriefEntry; onClick: () => void }) {
  const badge = sourceLabel(entry.source_type)
  return (
    <li>
      <button
        type="button"
        onClick={onClick}
        className="w-full rounded-lg border border-slate-200 bg-[#fbf8f3]/70 px-2.5 py-2 text-left transition hover:border-indigo-300 hover:bg-white"
      >
        <div className="flex items-start justify-between gap-2">
          <span className="text-xs font-semibold text-[#1d1b3f]">
            {entry.topic ? `${entry.topic}: ` : ''}
            {entry.title}
          </span>
          <span
            className={`shrink-0 rounded px-1.5 py-0.5 text-[9px] font-bold tracking-wide ring-1 ${badge.className}`}
          >
            {badge.label}
          </span>
        </div>
        {entry.evidence[0] && (
          <p className="mt-0.5 font-mono text-[10.5px] text-slate-600">
            “{entry.evidence[0].quote}”
          </p>
        )}
      </button>
    </li>
  )
}

function OpenBriefRow({ entry, onClick }: { entry: OpenEntry; onClick: () => void }) {
  const badge = sourceLabel(entry.source_type)
  const reasonLabel =
    entry.reason === 'awaiting_review'
      ? 'Awaiting approval'
      : entry.reason === 'needs_revision'
        ? 'Needs revision'
        : 'Unclear'

  return (
    <li>
      <button
        type="button"
        onClick={onClick}
        className="w-full rounded-lg border border-amber-200/80 bg-[#fff9ec]/70 px-2.5 py-2 text-left transition hover:border-amber-400 hover:bg-white"
      >
        <div className="flex items-start justify-between gap-2">
          <span className="text-xs font-semibold text-slate-900">
            {entry.topic ? `${entry.topic}: ` : ''}
            {entry.title}
          </span>
          <span
            className={`shrink-0 rounded px-1.5 py-0.5 text-[9px] font-bold tracking-wide ring-1 ${badge.className}`}
          >
            {badge.label}
          </span>
        </div>
        <p className="mt-0.5 text-[10.5px] text-amber-900">
          {reasonLabel}
          {entry.notes[0] ? ` · ${entry.notes[0]}` : ''}
        </p>
      </button>
    </li>
  )
}

function QuestionCard({
  question,
  isBusy,
  onAnswer,
}: {
  question: Question
  isBusy: boolean
  onAnswer: (
    answer: string,
    target: { decision_id?: string | null; contradiction_id?: string | null },
  ) => Promise<AnswerResult | null>
}) {
  const [open, setOpen] = useState(false)
  const [draft, setDraft] = useState('')
  const [feedback, setFeedback] = useState<{ settled: boolean; reason: string } | null>(null)
  const pBadge = priorityBadge(question.priority)

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (!draft.trim()) return
    const result = await onAnswer(draft.trim(), {
      decision_id: question.decision_id,
      contradiction_id: question.contradiction_id,
    })
    if (result) {
      setFeedback({ settled: result.settled, reason: result.reason })
      if (result.settled) {
        setDraft('')
        setOpen(false)
      }
    }
  }

  return (
    <article className="rounded-xl border border-slate-200 bg-[#fbf8f3]/60 p-3">
      <div className="flex items-start gap-2.5">
        <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#1d1b3f] text-xs font-bold text-[#f2b949]">
          {question.rank}
        </span>
        <div className="min-w-0 flex-1">
          <p className="text-xs leading-snug font-semibold text-[#1d1b3f]">{question.text}</p>
          <div className="mt-1.5 flex flex-wrap items-center gap-1">
            <span className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ring-1 ${pBadge.className}`}>
              {pBadge.label}
            </span>
            <span className="rounded bg-white px-1.5 py-0.5 font-mono text-[10px] font-medium text-slate-600 ring-1 ring-slate-200">
              {question.contradiction_id ? 'CON-01' : question.decision_id}
            </span>
            {question.impacts.map((impact) => (
              <span
                key={impact}
                className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] text-indigo-700 capitalize"
              >
                {impact}
              </span>
            ))}
          </div>
          <p className="mt-1.5 text-[11px] leading-relaxed text-slate-600">{question.why}</p>

          {feedback && (
            <p
              className={`mt-1.5 rounded-lg px-2 py-1 text-[11px] ${
                feedback.settled
                  ? 'bg-emerald-50 text-emerald-900'
                  : 'bg-amber-50 text-amber-900'
              }`}
            >
              {feedback.reason}
            </p>
          )}

          <div className="mt-2">
            {open ? (
              <form onSubmit={submit} className="space-y-1.5">
                <input
                  type="text"
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  maxLength={2000}
                  required
                  placeholder="Client's answer…"
                  className="w-full rounded-lg border-0 bg-white px-2.5 py-1.5 text-xs ring-1 ring-slate-300 focus:ring-2 focus:ring-[#1d1b3f] focus:outline-none"
                />
                <div className="flex justify-end gap-1.5">
                  <button
                    type="button"
                    onClick={() => setOpen(false)}
                    className="rounded px-2 py-1 text-[11px] text-slate-500 hover:bg-slate-200/60"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={isBusy || !draft.trim()}
                    className="inline-flex items-center gap-1 rounded-lg bg-[#1d1b3f] px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-[#2a2757] disabled:opacity-50"
                  >
                    {isBusy && <SpinnerIcon className="h-3 w-3" />}
                    Save answer
                  </button>
                </div>
              </form>
            ) : (
              <button
                type="button"
                onClick={() => setOpen(true)}
                className="text-[11px] font-semibold text-[#1d1b3f] underline underline-offset-2 hover:text-indigo-700"
              >
                + Record client answer
              </button>
            )}
          </div>
        </div>
      </div>
    </article>
  )
}
