import { useMemo } from 'react'

import type { Analysis, SourceText } from '../types/api'

export interface ActiveSpan {
  sourceId: string
  start: number
  end: number
}

type Kind = 'confirmed' | 'unclear' | 'conflict' | 'ignored'

interface Span {
  start: number
  end: number
  itemId?: string
  kind: Kind
  label: string
}

const ORDER: Kind[] = ['ignored', 'conflict', 'unclear', 'confirmed']

interface MessageSheetProps {
  analysis: Analysis
  activeItemId: string | null
  activeSpan: ActiveSpan | null
  onSelectItem: (itemId: string) => void
}

/**
 * The client's words with marks on them. Offsets from the backend are UTF-16 units, the same as
 * JavaScript string indexes. Text is always rendered as text, never as HTML.
 */
export function MessageSheet({
  analysis,
  activeItemId,
  activeSpan,
  onSelectItem,
}: MessageSheetProps) {
  const spans = useMemo(() => collectSpans(analysis), [analysis])
  const [message, ...answers] = analysis.sources
  const shared = { activeItemId, activeSpan, onSelectItem }

  return (
    <div className="set">
      <section className="sheet" tabIndex={0} aria-label="The client’s message with marks">
        <h2>What the client wrote</h2>
        <MarkedText source={message} spans={spans.get(message.id) ?? []} {...shared} />
        {answers.map((answer) => (
          <div key={answer.id} className="answer-source">
            <h3>Answer you recorded</h3>
            <MarkedText source={answer} spans={spans.get(answer.id) ?? []} {...shared} />
          </div>
        ))}
        <div className="key">
          <mark className="m-confirmed">Client said it</mark>
          <mark className="m-unclear">Unclear</mark>
          {analysis.contradictions.length > 0 && <mark className="m-conflict">Conflict</mark>}
          {analysis.warnings.length > 0 && (
            <mark className="m-ignored">Instruction to the AI, ignored</mark>
          )}
        </div>
      </section>
    </div>
  )
}

function collectSpans(analysis: Analysis): Map<string, Span[]> {
  const map = new Map<string, Span[]>()
  const add = (sourceId: string, span: Span) => {
    if (span.end > span.start) map.set(sourceId, [...(map.get(sourceId) ?? []), span])
  }
  for (const item of analysis.items) {
    if (item.review.status === 'REJECTED') continue
    for (const { source_id, start, end } of item.evidence) {
      const confirmed = item.classification === 'CONFIRMED'
      add(source_id, {
        start,
        end,
        itemId: item.id,
        kind: confirmed ? 'confirmed' : 'unclear',
        label: `${confirmed ? 'Client said it' : 'Unclear'}: ${item.title}`,
      })
    }
  }
  for (const conflict of analysis.contradictions) {
    for (const { source_id, start, end } of conflict.statements) {
      add(source_id, { start, end, kind: 'conflict', label: conflict.explanation })
    }
  }
  for (const { evidence } of analysis.warnings) {
    const { source_id, start, end } = evidence
    add(source_id, { start, end, kind: 'ignored', label: 'Instruction to the AI, ignored' })
  }
  return map
}

function MarkedText({
  source,
  spans,
  activeItemId,
  activeSpan,
  onSelectItem,
}: Omit<MessageSheetProps, 'analysis'> & { source: SourceText; spans: Span[] }) {
  const cuts = [...new Set([0, source.text.length, ...spans.flatMap((s) => [s.start, s.end])])]
    .filter((cut) => cut <= source.text.length)
    .sort((a, b) => a - b)

  return (
    <p className="message">
      {cuts.slice(0, -1).map((start, index) => {
        const end = cuts[index + 1]
        const text = source.text.slice(start, end)
        const covering = spans.filter((s) => s.start < end && s.end > start)
        if (covering.length === 0) return <span key={start}>{text}</span>

        const top = [...covering].sort((a, b) => ORDER.indexOf(a.kind) - ORDER.indexOf(b.kind))[0]
        // Several items can share a sentence; the shortest quote is the most specific one.
        const target = covering
          .filter((s) => s.itemId)
          .sort((a, b) => a.end - a.start - (b.end - b.start))[0]?.itemId
        const on =
          covering.some((s) => s.itemId && s.itemId === activeItemId) ||
          (activeSpan?.sourceId === source.id && activeSpan.start < end && activeSpan.end > start)
        const action = target
          ? {
              role: 'button',
              tabIndex: 0,
              onClick: () => onSelectItem(target),
              onKeyDown: (event: React.KeyboardEvent) => {
                if (event.key === 'Enter' || event.key === ' ') {
                  event.preventDefault()
                  onSelectItem(target)
                }
              },
            }
          : {}
        return (
          <mark
            key={start}
            className={`m-${top.kind}${on ? ' on' : ''}`}
            title={covering.map((s) => s.label).join('\n')}
            {...action}
          >
            {text}
          </mark>
        )
      })}
    </p>
  )
}
