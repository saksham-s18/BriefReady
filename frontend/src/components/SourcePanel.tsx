import { useMemo } from 'react'

import { formatTimestamp } from '../lib/format'
import type { Analysis, SourceText } from '../types/api'

interface HighlightSpan {
  start: number
  end: number
  itemId?: string
  kind: 'CONFIRMED' | 'UNCLEAR' | 'CONFLICT' | 'INJECTION'
  label: string
}

interface SourcePanelProps {
  analysis: Analysis
  activeItemId: string | null
  activeSpan: { sourceId: string; start: number; end: number } | null
  onSelectItem: (itemId: string) => void
  onHoverItem: (itemId: string | null) => void
}

/**
 * Column 1: Verbatim original client request + freelancer-reported client answers.
 * Offsets are UTF-16 code units, matching JavaScript string slices exactly.
 * Never uses dangerouslySetInnerHTML.
 */
export function SourcePanel({
  analysis,
  activeItemId,
  activeSpan,
  onSelectItem,
  onHoverItem,
}: SourcePanelProps) {
  const spansBySource = useMemo(() => {
    const map = new Map<string, HighlightSpan[]>()
    const add = (sourceId: string, span: HighlightSpan) => {
      if (span.end <= span.start) return
      const existing = map.get(sourceId) ?? []
      existing.push(span)
      map.set(sourceId, existing)
    }

    for (const item of analysis.items) {
      if (item.review.status === 'REJECTED') continue
      for (const ev of item.evidence) {
        add(ev.source_id, {
          start: ev.start,
          end: ev.end,
          itemId: item.id,
          kind: item.classification,
          label: `${item.classification}: ${item.title}`,
        })
      }
    }

    for (const conflict of analysis.contradictions) {
      for (const stmt of conflict.statements) {
        add(stmt.source_id, {
          start: stmt.start,
          end: stmt.end,
          kind: 'CONFLICT',
          label: `CON-01 Conflict: ${conflict.subject}`,
        })
      }
    }

    for (const warning of analysis.warnings) {
      add(warning.evidence.source_id, {
        start: warning.evidence.start,
        end: warning.evidence.end,
        kind: 'INJECTION',
        label: 'Ignored prompt-injection text',
      })
    }

    return map
  }, [analysis.items, analysis.contradictions, analysis.warnings])

  return (
    <section className="flex flex-col rounded-2xl border border-slate-200 bg-white shadow-sm lg:sticky lg:top-[76px] lg:max-h-[calc(100vh-100px)]">
      <div className="border-b border-slate-100 px-4 py-3.5">
        <h3 className="text-sm font-semibold text-[#1d1b3f]">Original request</h3>
        <p className="mt-0.5 text-xs text-slate-500">
          Verbatim text with linked evidence spans. Click any highlight to jump to its item.
        </p>
        <div className="mt-2.5 flex flex-wrap gap-1.5 text-[10px] font-semibold tracking-wide">
          <span className="rounded bg-[#dcfce7] px-2 py-0.5 text-[#065f46]">CONFIRMED</span>
          <span className="rounded bg-[#fef3c7] px-2 py-0.5 text-[#92400e]">UNCLEAR</span>
          <span className="rounded bg-[#ffe4e6] px-2 py-0.5 text-[#9f1239]">CONFLICT</span>
          <span className="rounded border border-dashed border-rose-400 bg-rose-50 px-2 py-0.5 text-rose-700">
            INJECTION
          </span>
        </div>
      </div>

      <div className="scrollbar-thin flex-1 space-y-4 overflow-y-auto p-4">
        {analysis.sources.map((source) => (
          <SourceCard
            key={source.id}
            source={source}
            spans={spansBySource.get(source.id) ?? []}
            activeItemId={activeItemId}
            activeSpan={activeSpan?.sourceId === source.id ? activeSpan : null}
            onSelectItem={onSelectItem}
            onHoverItem={onHoverItem}
          />
        ))}
      </div>
    </section>
  )
}

interface Segment {
  start: number
  end: number
  text: string
  spans: HighlightSpan[]
}

function buildSegments(text: string, spans: HighlightSpan[]): Segment[] {
  if (spans.length === 0) {
    return [{ start: 0, end: text.length, text, spans: [] }]
  }
  const points = new Set<number>([0, text.length])
  for (const span of spans) {
    points.add(Math.max(0, Math.min(text.length, span.start)))
    points.add(Math.max(0, Math.min(text.length, span.end)))
  }
  const sorted = Array.from(points).sort((a, b) => a - b)
  const segments: Segment[] = []
  for (let i = 0; i < sorted.length - 1; i += 1) {
    const start = sorted[i]
    const end = sorted[i + 1]
    if (end <= start) continue
    const covering = spans.filter((s) => s.start < end && s.end > start)
    segments.push({ start, end, text: text.slice(start, end), spans: covering })
  }
  return segments
}

function pickTopSpan(spans: HighlightSpan[], activeItemId: string | null): HighlightSpan {
  if (activeItemId) {
    const matching = spans.find((s) => s.itemId === activeItemId)
    if (matching) return matching
  }
  const priority = { INJECTION: 0, CONFLICT: 1, UNCLEAR: 2, CONFIRMED: 3 }
  return [...spans].sort((a, b) => priority[a.kind] - priority[b.kind])[0]
}

function SourceCard({
  source,
  spans,
  activeItemId,
  activeSpan,
  onSelectItem,
  onHoverItem,
}: {
  source: SourceText
  spans: HighlightSpan[]
  activeItemId: string | null
  activeSpan: { sourceId: string; start: number; end: number } | null
  onSelectItem: (itemId: string) => void
  onHoverItem: (itemId: string | null) => void
}) {
  const segments = useMemo(() => buildSegments(source.text, spans), [source.text, spans])
  const isAnswer = source.type === 'CLIENT_RESPONSE'

  return (
    <article
      className={`rounded-xl border p-3.5 ${
        isAnswer ? 'border-teal-200 bg-teal-50/40' : 'border-slate-200 bg-[#fbf8f3]/70'
      }`}
    >
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <div className="flex items-center gap-1.5">
          <span
            className={`rounded-full px-2 py-0.5 font-semibold tracking-wide uppercase ${
              isAnswer ? 'bg-teal-100 text-teal-800' : 'bg-[#1d1b3f] text-white'
            }`}
          >
            {isAnswer ? 'Client answer' : 'Pasted brief'}
          </span>
          {isAnswer && (
            <span className="rounded bg-amber-100 px-1.5 py-0.5 font-medium text-amber-800">
              Reported by you
            </span>
          )}
          {(source.decision_id || source.contradiction_id) && (
            <span className="font-mono text-[10px] text-slate-500">
              {source.decision_id ?? source.contradiction_id}
            </span>
          )}
        </div>
        <span className="text-slate-400">{formatTimestamp(source.added_at)}</span>
      </div>

      <p className="whitespace-pre-wrap break-words text-[13.5px] leading-7 text-slate-800">
        {segments.map((segment) => {
          if (segment.spans.length === 0) {
            return <span key={segment.start}>{segment.text}</span>
          }

          const top = pickTopSpan(segment.spans, activeItemId)
          const isFocusedItem = Boolean(
            activeItemId && segment.spans.some((s) => s.itemId === activeItemId),
          )
          const isFocusedSpan = Boolean(
            activeSpan && activeSpan.start < segment.end && activeSpan.end > segment.start,
          )
          const highlighted = isFocusedItem || isFocusedSpan

          const baseClass =
            top.kind === 'INJECTION'
              ? 'border-b-2 border-dashed border-rose-500 bg-rose-100/70 text-rose-950'
              : top.kind === 'CONFLICT'
                ? 'border-b-2 border-rose-500 bg-rose-100/80 text-rose-950'
                : top.kind === 'UNCLEAR'
                  ? 'bg-[#fef3c7] text-[#78350f] hover:bg-amber-200'
                  : 'bg-[#dcfce7] text-[#065f46] hover:bg-emerald-200'

          const clickableItemId =
            segment.spans.find((s) => s.itemId === activeItemId)?.itemId ??
            segment.spans.find((s) => s.itemId)?.itemId

          return (
            <mark
              key={segment.start}
              title={segment.spans.map((s) => s.label).join('\n')}
              onClick={() => clickableItemId && onSelectItem(clickableItemId)}
              onMouseEnter={() => clickableItemId && onHoverItem(clickableItemId)}
              onMouseLeave={() => onHoverItem(null)}
              className={`rounded-[4px] px-0.5 transition ${baseClass} ${
                clickableItemId ? 'cursor-pointer' : ''
              } ${highlighted ? 'ring-2 ring-[#1d1b3f] ring-offset-1' : ''}`}
            >
              {segment.text}
            </mark>
          )
        })}
      </p>
    </article>
  )
}
