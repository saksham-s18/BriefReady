import { formatTimestamp, reviewStatusBadge } from '../lib/format'
import type { Analysis, AnswerResult, ReviewStatus } from '../types/api'
import { ContradictionCard } from './ContradictionCard'
import { DecisionCard } from './DecisionCard'
import { CheckCircleIcon, SpinnerIcon } from './Icons'
import { ItemCard } from './ItemCard'

export type ReviewTab =
  | 'all'
  | 'confirmed'
  | 'unclear'
  | 'missing'
  | 'conflicts'
  | 'deliverables'
  | 'audit'

interface ReviewPanelProps {
  analysis: Analysis
  tab: ReviewTab
  onTabChange: (tab: ReviewTab) => void
  activeItemId: string | null
  busyItemId: string | null
  busyAnswerKey: string | null
  bulkApproving: boolean
  onSelectItem: (itemId: string) => void
  onHoverItem: (itemId: string | null) => void
  onJumpToSpan: (sourceId: string, start: number, end: number) => void
  onReview: (
    itemId: string,
    status: ReviewStatus,
    revision: number,
    note?: string | null,
  ) => Promise<boolean>
  onApproveAllConfirmed: () => Promise<void>
  onEdit: (
    itemId: string,
    revision: number,
    title: string,
    description: string,
  ) => Promise<boolean>
  onAnswer: (
    answer: string,
    target: { decision_id?: string | null; contradiction_id?: string | null },
  ) => Promise<AnswerResult | null>
}

export function ReviewPanel({
  analysis,
  tab,
  onTabChange,
  activeItemId,
  busyItemId,
  busyAnswerKey,
  bulkApproving,
  onSelectItem,
  onHoverItem,
  onJumpToSpan,
  onReview,
  onApproveAllConfirmed,
  onEdit,
  onAnswer,
}: ReviewPanelProps) {
  const confirmedItems = analysis.items.filter((i) => i.classification === 'CONFIRMED')
  const unclearItems = analysis.items.filter((i) => i.classification === 'UNCLEAR')
  const openDecisions = analysis.decisions.filter(
    (d) => d.status === 'MISSING' || d.status === 'UNCLEAR',
  )
  const resolvedDecisions = analysis.decisions.filter((d) => d.status === 'RESOLVED')
  const naDecisions = analysis.decisions.filter((d) => d.status === 'NOT_APPLICABLE')
  const pendingConfirmedCount = confirmedItems.filter((i) => i.review.status === 'PENDING').length

  const tabs: { id: ReviewTab; label: string; count: number; tone?: string }[] = [
    { id: 'all', label: 'All', count: analysis.items.length },
    { id: 'confirmed', label: 'Confirmed', count: confirmedItems.length, tone: 'text-emerald-700' },
    { id: 'unclear', label: 'Unclear', count: unclearItems.length, tone: 'text-amber-700' },
    { id: 'missing', label: 'Missing', count: openDecisions.length, tone: 'text-rose-700' },
    {
      id: 'conflicts',
      label: 'Conflicts',
      count: analysis.contradictions.length,
      tone: 'text-rose-700',
    },
    { id: 'deliverables', label: 'Deliverables', count: analysis.deliverables.length },
    { id: 'audit', label: 'Audit log', count: analysis.audit_log.length },
  ]

  const visibleItems =
    tab === 'confirmed' ? confirmedItems : tab === 'unclear' ? unclearItems : analysis.items

  return (
    <section className="flex flex-col rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-100 px-4 pt-3.5 pb-2.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-[#1d1b3f]">Evidence ledger &amp; review</h3>
            <p className="text-xs text-slate-500">
              Confirmed ≠ Approved. Review each confirmed quote to unlock the brief.
            </p>
          </div>
          {pendingConfirmedCount > 0 && (
            <button
              type="button"
              disabled={bulkApproving}
              onClick={onApproveAllConfirmed}
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-700 disabled:opacity-60"
            >
              {bulkApproving ? (
                <SpinnerIcon className="h-3.5 w-3.5" />
              ) : (
                <CheckCircleIcon className="h-3.5 w-3.5" />
              )}
              <span>Approve all confirmed ({pendingConfirmedCount})</span>
            </button>
          )}
        </div>

        {/* Filter tabs */}
        <div className="mt-3 flex flex-wrap gap-1.5">
          {tabs.map((t) => {
            const active = tab === t.id
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => onTabChange(t.id)}
                className={`inline-flex shrink-0 items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition ${
                  active
                    ? 'bg-[#1d1b3f] text-white'
                    : 'bg-slate-50 text-slate-600 hover:bg-slate-100'
                }`}
              >
                <span>{t.label}</span>
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[10px] tabular-nums ${
                    active
                      ? 'bg-white/20 text-white'
                      : `bg-white ring-1 ring-slate-200 ${t.tone ?? 'text-slate-600'}`
                  }`}
                >
                  {t.count}
                </span>
              </button>
            )
          })}
        </div>
      </div>

      <div className="space-y-3 p-4">
        {/* Requirement items */}
        {(tab === 'all' || tab === 'confirmed' || tab === 'unclear') && (
          <>
            {tab === 'all' && analysis.contradictions.length > 0 && (
              <div className="space-y-2.5">
                {analysis.contradictions.map((conflict) => (
                  <ContradictionCard
                    key={conflict.id}
                    conflict={conflict}
                    isBusy={busyAnswerKey === conflict.id}
                    onAnswer={(text, cid) => onAnswer(text, { contradiction_id: cid })}
                    onJumpToSpan={onJumpToSpan}
                  />
                ))}
              </div>
            )}

            {visibleItems.length === 0 ? (
              <EmptyState message="No requirements match this filter." />
            ) : (
              visibleItems.map((item) => (
                <ItemCard
                  key={item.id}
                  item={item}
                  isSelected={activeItemId === item.id}
                  isBusy={busyItemId === item.id}
                  onSelect={() => onSelectItem(item.id)}
                  onHover={(hovered) => onHoverItem(hovered ? item.id : null)}
                  onJumpToSpan={onJumpToSpan}
                  onReview={(status, note) => onReview(item.id, status, item.revision, note)}
                  onEdit={(title, description) => onEdit(item.id, item.revision, title, description)}
                />
              ))
            )}
          </>
        )}

        {/* Missing & checklist decisions */}
        {tab === 'missing' && (
          <div className="space-y-4">
            {openDecisions.length > 0 ? (
              <div className="space-y-2.5">
                <h4 className="text-xs font-semibold tracking-wide text-rose-700 uppercase">
                  Open decisions ({openDecisions.length})
                </h4>
                {openDecisions.map((decision) => (
                  <DecisionCard
                    key={decision.id}
                    decision={decision}
                    isBusy={busyAnswerKey === decision.id}
                    onAnswer={(text, did) => onAnswer(text, { decision_id: did })}
                    onJumpToSpan={onJumpToSpan}
                  />
                ))}
              </div>
            ) : (
              <EmptyState
                message={
                  analysis.project_type.value
                    ? 'All checklist decisions for this project type are resolved!'
                    : 'No project type detected. Start a new analysis and pick Website, Branding, or Web App to run a checklist.'
                }
              />
            )}

            {resolvedDecisions.length > 0 && (
              <div className="space-y-2.5">
                <h4 className="text-xs font-semibold tracking-wide text-emerald-700 uppercase">
                  Resolved ({resolvedDecisions.length})
                </h4>
                {resolvedDecisions.map((decision) => (
                  <DecisionCard
                    key={decision.id}
                    decision={decision}
                    isBusy={busyAnswerKey === decision.id}
                    onAnswer={(text, did) => onAnswer(text, { decision_id: did })}
                    onJumpToSpan={onJumpToSpan}
                  />
                ))}
              </div>
            )}

            {naDecisions.length > 0 && (
              <details className="rounded-xl border border-slate-200 bg-slate-50/70 p-3">
                <summary className="cursor-pointer text-xs font-semibold text-slate-600">
                  Not applicable for this brief ({naDecisions.length})
                </summary>
                <div className="mt-3 space-y-2">
                  {naDecisions.map((decision) => (
                    <DecisionCard
                      key={decision.id}
                      decision={decision}
                      isBusy={busyAnswerKey === decision.id}
                      onAnswer={(text, did) => onAnswer(text, { decision_id: did })}
                      onJumpToSpan={onJumpToSpan}
                    />
                  ))}
                </div>
              </details>
            )}
          </div>
        )}

        {/* Contradictions */}
        {tab === 'conflicts' &&
          (analysis.contradictions.length === 0 ? (
            <EmptyState message="No contradictions detected between statements in the current sources." />
          ) : (
            <div className="space-y-3">
              {analysis.contradictions.map((conflict) => (
                <ContradictionCard
                  key={conflict.id}
                  conflict={conflict}
                  isBusy={busyAnswerKey === conflict.id}
                  onAnswer={(text, cid) => onAnswer(text, { contradiction_id: cid })}
                  onJumpToSpan={onJumpToSpan}
                />
              ))}
            </div>
          ))}

        {/* Deliverables checklist */}
        {tab === 'deliverables' &&
          (analysis.deliverables.length === 0 ? (
            <EmptyState message="No freelancer deliverables extracted yet." />
          ) : (
            <ul className="space-y-2">
              {analysis.deliverables.map((del) => {
                const rBadge = reviewStatusBadge(del.review_status)
                return (
                  <li
                    key={del.item_id}
                    className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 p-3 transition hover:border-indigo-300"
                  >
                    <button
                      type="button"
                      onClick={() => {
                        onTabChange('all')
                        onSelectItem(del.item_id)
                      }}
                      className="text-left"
                    >
                      <p className="text-sm font-semibold text-[#1d1b3f]">{del.title}</p>
                      {del.evidence[0] && (
                        <p className="mt-0.5 font-mono text-[11px] text-slate-500">
                          “{del.evidence[0].quote}”
                        </p>
                      )}
                    </button>
                    <div className="flex shrink-0 flex-col items-end gap-1">
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                          del.status === 'CONFIRMED'
                            ? 'bg-[#dcfce7] text-[#065f46]'
                            : 'bg-[#fef3c7] text-[#92400e]'
                        }`}
                      >
                        {del.status.replace(/_/g, ' ')}
                      </span>
                      <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${rBadge.className}`}>
                        {rBadge.label}
                      </span>
                    </div>
                  </li>
                )
              })}
            </ul>
          ))}

        {/* Audit log */}
        {tab === 'audit' &&
          (analysis.audit_log.length === 0 ? (
            <EmptyState message="No audit events yet." />
          ) : (
            <ol className="relative space-y-2.5 border-l border-slate-200 pl-4">
              {[...analysis.audit_log].reverse().map((event, idx) => (
                <li key={`${event.at}-${idx}`} className="relative">
                  <span
                    className={`absolute top-1.5 -left-[21px] h-2.5 w-2.5 rounded-full ring-2 ring-white ${
                      event.actor === 'freelancer' ? 'bg-[#1d1b3f]' : 'bg-teal-500'
                    }`}
                  />
                  <div className="rounded-lg bg-slate-50 px-3 py-2 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-[10px] font-bold tracking-wide text-slate-700 uppercase">
                        {event.type.replace(/_/g, ' ')}
                      </span>
                      <span className="text-[10px] text-slate-400">
                        {event.actor} · {formatTimestamp(event.at)}
                      </span>
                    </div>
                    <p className="mt-0.5 text-slate-700">{event.detail}</p>
                    {event.item_id && (
                      <button
                        type="button"
                        onClick={() => {
                          onTabChange('all')
                          onSelectItem(event.item_id!)
                        }}
                        className="mt-1 font-mono text-[10px] text-indigo-700 underline"
                      >
                        Jump to {event.item_id}
                      </button>
                    )}
                  </div>
                </li>
              ))}
            </ol>
          ))}
      </div>
    </section>
  )
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 px-4 py-8 text-center text-xs text-slate-500">
      {message}
    </div>
  )
}
