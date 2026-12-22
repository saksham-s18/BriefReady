import { useState } from 'react'

import { reviewStatusBadge, sourceLabel } from '../lib/format'
import type { Item, ReviewStatus } from '../types/api'
import {
  AlertTriangleIcon,
  CheckCircleIcon,
  EditIcon,
  ShieldCheckIcon,
  SpinnerIcon,
  XCircleIcon,
} from './Icons'

interface ItemCardProps {
  item: Item
  isSelected: boolean
  isBusy: boolean
  onSelect: () => void
  onHover: (hovered: boolean) => void
  onJumpToSpan: (sourceId: string, start: number, end: number) => void
  onReview: (status: ReviewStatus, note?: string | null) => Promise<boolean>
  onEdit: (title: string, description: string) => Promise<boolean>
}

export function ItemCard({
  item,
  isSelected,
  isBusy,
  onSelect,
  onHover,
  onJumpToSpan,
  onReview,
  onEdit,
}: ItemCardProps) {
  const [editing, setEditing] = useState(false)
  const [draftTitle, setDraftTitle] = useState(item.title)
  const [draftDescription, setDraftDescription] = useState(item.description)
  const [showNote, setShowNote] = useState(false)
  const [note, setNote] = useState(item.review.note ?? '')
  const [showPassed, setShowPassed] = useState(false)

  const confirmed = item.classification === 'CONFIRMED'
  const srcBadge = sourceLabel(item.source_type)
  const wordingBadge =
    item.wording_source === 'HUMAN_EDIT' ? sourceLabel('HUMAN_EDIT') : null
  const revBadge = reviewStatusBadge(item.review.status)

  function openEdit() {
    setDraftTitle(item.title)
    setDraftDescription(item.description)
    setEditing(true)
  }

  async function saveEdit(event: React.FormEvent) {
    event.preventDefault()
    if (!draftTitle.trim()) return
    const ok = await onEdit(draftTitle.trim(), draftDescription.trim())
    if (ok) setEditing(false)
  }

  async function applyReview(status: ReviewStatus) {
    const ok = await onReview(status, showNote ? note.trim() || null : item.review.note)
    if (ok) setShowNote(false)
  }

  return (
    <article
      id={`item-${item.id}`}
      onClick={onSelect}
      onMouseEnter={() => onHover(true)}
      onMouseLeave={() => onHover(false)}
      className={`rounded-xl border bg-white p-3.5 transition ${
        isSelected
          ? 'border-[#1d1b3f] shadow-md ring-2 ring-[#1d1b3f]/15'
          : 'border-slate-200 hover:border-slate-300 hover:shadow-sm'
      } ${item.review.status === 'REJECTED' ? 'opacity-65' : ''}`}
    >
      {/* Top badges row */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold tracking-wide uppercase ${
              confirmed
                ? 'bg-[#dcfce7] text-[#065f46]'
                : 'bg-[#fef3c7] text-[#92400e]'
            }`}
          >
            {confirmed ? (
              <CheckCircleIcon className="h-3 w-3" />
            ) : (
              <AlertTriangleIcon className="h-3 w-3" />
            )}
            {item.classification}
          </span>

          {item.excluded && (
            <span className="rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-bold tracking-wide text-rose-800 uppercase">
              Not included
            </span>
          )}

          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600 capitalize">
            {item.kind}
          </span>

          {item.responsibility !== 'unspecified' && (
            <span className="rounded-full bg-sky-50 px-2 py-0.5 text-[10px] font-semibold text-sky-800 ring-1 ring-sky-200">
              {item.responsibility === 'client' ? 'Client provides' : 'Freelancer'}
            </span>
          )}

          <span
            className={`rounded px-1.5 py-0.5 text-[10px] font-bold tracking-wide ring-1 ${srcBadge.className}`}
          >
            {srcBadge.label}
          </span>
          {wordingBadge && (
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] font-bold tracking-wide ring-1 ${wordingBadge.className}`}
            >
              {wordingBadge.label}
            </span>
          )}
        </div>

        <div className="flex items-center gap-1.5">
          <span className="font-mono text-[10px] text-slate-400">rev {item.revision}</span>
          <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${revBadge.className}`}>
            {revBadge.label}
          </span>
        </div>
      </div>

      {/* Title & description OR inline editor */}
      {editing ? (
        <form onSubmit={saveEdit} className="mt-3 space-y-2 rounded-lg bg-amber-50/60 p-3 ring-1 ring-amber-200">
          <p className="text-[11px] font-medium text-amber-900">
            Editing re-runs the Assumption Firewall. If the new wording is unsupported or vague,
            the item becomes UNCLEAR and any prior approval is revoked.
          </p>
          <input
            type="text"
            value={draftTitle}
            onChange={(event) => setDraftTitle(event.target.value)}
            maxLength={200}
            required
            placeholder="Requirement title"
            className="w-full rounded-lg border-0 bg-white px-2.5 py-1.5 text-sm font-medium text-slate-900 ring-1 ring-slate-300 focus:ring-2 focus:ring-[#1d1b3f] focus:outline-none"
          />
          <textarea
            value={draftDescription}
            onChange={(event) => setDraftDescription(event.target.value)}
            maxLength={1000}
            rows={2}
            placeholder="Optional description"
            className="w-full rounded-lg border-0 bg-white px-2.5 py-1.5 text-xs text-slate-700 ring-1 ring-slate-300 focus:ring-2 focus:ring-[#1d1b3f] focus:outline-none"
          />
          <div className="flex items-center justify-end gap-2">
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="rounded-lg px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-white"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isBusy || !draftTitle.trim()}
              className="inline-flex items-center gap-1 rounded-lg bg-[#1d1b3f] px-3 py-1 text-xs font-semibold text-white hover:bg-[#2a2757] disabled:opacity-50"
            >
              {isBusy && <SpinnerIcon className="h-3 w-3" />}
              Save &amp; re-check
            </button>
          </div>
        </form>
      ) : (
        <div className="mt-2.5">
          <div className="flex items-start justify-between gap-2">
            <h4 className="text-sm font-semibold text-[#1d1b3f]">{item.title}</h4>
            <button
              type="button"
              onClick={(event) => {
                event.stopPropagation()
                openEdit()
              }}
              aria-label={`Edit ${item.title}`}
              className="shrink-0 rounded p-1 text-slate-400 transition hover:bg-slate-100 hover:text-[#1d1b3f]"
              title="Edit wording (re-runs firewall)"
            >
              <EditIcon className="h-3.5 w-3.5" />
            </button>
          </div>
          {item.description && (
            <p className="mt-0.5 text-xs leading-relaxed text-slate-600">{item.description}</p>
          )}
        </div>
      )}

      {/* Evidence quotes */}
      {item.evidence.length > 0 ? (
        <div className="mt-2.5 space-y-1.5">
          {item.evidence.map((ev, idx) => (
            <button
              key={`${ev.source_id}-${ev.start}-${idx}`}
              type="button"
              onClick={(event) => {
                event.stopPropagation()
                onJumpToSpan(ev.source_id, ev.start, ev.end)
              }}
              className="block w-full rounded-lg border border-slate-200/80 bg-[#fbf8f3] px-2.5 py-2 text-left transition hover:border-indigo-300 hover:bg-indigo-50/40"
            >
              <div className="flex items-center justify-between gap-2 text-[10px] font-medium text-slate-500">
                <span>
                  {ev.source_id === 'brief' ? 'From pasted brief' : `From ${ev.source_id}`}
                </span>
                <span className="font-mono">
                  [{ev.start}–{ev.end}]
                </span>
              </div>
              <p className="mt-0.5 font-mono text-xs leading-snug text-slate-800">“{ev.quote}”</p>
            </button>
          ))}
        </div>
      ) : (
        <p className="mt-2.5 rounded-lg border border-dashed border-rose-200 bg-rose-50/60 px-2.5 py-2 text-xs text-rose-800">
          No matching client quote found in the request.
        </p>
      )}

      {/* Firewall findings for UNCLEAR items */}
      {item.findings.length > 0 && (
        <div className="mt-2.5 space-y-1.5">
          {item.findings.map((finding, idx) => (
            <div
              key={`${finding.rule_id}-${idx}`}
              className="rounded-lg border border-amber-200 bg-[#fff9ec] px-2.5 py-2 text-xs"
            >
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="rounded bg-amber-200/80 px-1.5 py-0.5 font-mono text-[10px] font-bold text-amber-950">
                  {finding.rule_id}
                </span>
                <span className="font-semibold text-amber-950">{finding.rule_name}</span>
                {finding.trigger && (
                  <span className="font-mono text-[10px] text-amber-800">
                    “{finding.trigger}”
                  </span>
                )}
              </div>
              <p className="mt-1 text-amber-900">{finding.explanation}</p>
              <p className="mt-0.5 text-[11px] font-medium text-amber-800">
                Next: {finding.resolution}
              </p>
            </div>
          ))}
        </div>
      )}

      {/* Passed firewall rules (collapsible) */}
      {item.rules_passed.length > 0 && (
        <div className="mt-2">
          <button
            type="button"
            onClick={(event) => {
              event.stopPropagation()
              setShowPassed((prev) => !prev)
            }}
            className="inline-flex items-center gap-1 text-[11px] font-medium text-slate-500 hover:text-[#1d1b3f]"
          >
            <ShieldCheckIcon className="h-3 w-3 text-emerald-600" />
            <span>
              {showPassed ? 'Hide' : 'Show'} {item.rules_passed.length} passed firewall rules
            </span>
          </button>
          {showPassed && (
            <div className="mt-1.5 flex flex-wrap gap-1">
              {item.rules_passed.map((ruleId) => (
                <span
                  key={ruleId}
                  className="rounded bg-emerald-50 px-1.5 py-0.5 font-mono text-[10px] font-medium text-emerald-800 ring-1 ring-emerald-200"
                >
                  ✓ {ruleId}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Saved review note */}
      {item.review.note && !showNote && (
        <p className="mt-2 rounded-lg bg-slate-50 px-2.5 py-1.5 text-xs text-slate-600">
          <strong className="font-medium text-slate-700">Note:</strong> {item.review.note}
        </p>
      )}

      {/* Review controls */}
      <div
        className="mt-3 border-t border-slate-100 pt-2.5"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            disabled={!confirmed || isBusy || item.review.status === 'APPROVED'}
            onClick={() => applyReview('APPROVED')}
            title={
              !confirmed
                ? 'Only CONFIRMED items can be approved (backend returns 409 item_not_confirmed)'
                : 'Approve this confirmed item for export'
            }
            className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-semibold text-white transition hover:bg-emerald-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-400"
          >
            <CheckCircleIcon className="h-3.5 w-3.5" />
            Approve
          </button>

          <button
            type="button"
            disabled={isBusy || item.review.status === 'NEEDS_REVISION'}
            onClick={() => applyReview('NEEDS_REVISION')}
            className="inline-flex items-center gap-1 rounded-lg bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-900 ring-1 ring-amber-200 transition hover:bg-amber-100 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Flag revision
          </button>

          <button
            type="button"
            disabled={isBusy || item.review.status === 'REJECTED'}
            onClick={() => applyReview('REJECTED')}
            className="inline-flex items-center gap-1 rounded-lg bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 ring-1 ring-slate-200 transition hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
          >
            <XCircleIcon className="h-3.5 w-3.5" />
            Reject
          </button>

          {item.review.status !== 'PENDING' && (
            <button
              type="button"
              disabled={isBusy}
              onClick={() => applyReview('PENDING')}
              className="rounded-lg px-2 py-1 text-[11px] font-medium text-slate-500 hover:bg-slate-100 hover:text-slate-800"
            >
              Reset
            </button>
          )}

          <button
            type="button"
            onClick={() => setShowNote((prev) => !prev)}
            className="ml-auto text-[11px] font-medium text-slate-500 hover:text-[#1d1b3f]"
          >
            {showNote ? 'Hide note' : item.review.note ? 'Edit note' : '+ Note'}
          </button>

          {isBusy && <SpinnerIcon className="h-3.5 w-3.5 text-[#1d1b3f]" />}
        </div>

        {showNote && (
          <div className="mt-2 flex gap-2">
            <input
              type="text"
              value={note}
              onChange={(event) => setNote(event.target.value)}
              maxLength={1000}
              placeholder="Optional reviewer note saved with next action…"
              className="flex-1 rounded-lg border-0 bg-slate-50 px-2.5 py-1.5 text-xs ring-1 ring-slate-300 focus:bg-white focus:ring-2 focus:ring-[#1d1b3f] focus:outline-none"
            />
          </div>
        )}
      </div>
    </article>
  )
}
