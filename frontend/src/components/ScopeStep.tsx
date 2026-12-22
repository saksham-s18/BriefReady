import { useState } from 'react'

import type { Analysis, Item, ReviewStatus } from '../types/api'
import { AnswerForm, type OnAnswer } from './AnswerForm'
import type { ActiveSpan } from './MessageSheet'

interface ScopeStepProps {
  analysis: Analysis
  activeItemId: string | null
  busyItemId: string | null
  busyAnswerKey: string | null
  bulkApproving: boolean
  onSelectItem: (itemId: string | null) => void
  onShowSpan: (span: ActiveSpan) => void
  onReview: (itemId: string, status: ReviewStatus, revision: number) => Promise<boolean>
  onEdit: (id: string, revision: number, title: string, description: string) => Promise<boolean>
  onApproveAll: () => void
  onAnswer: OnAnswer
}

export function ScopeStep(props: ScopeStepProps) {
  const { analysis } = props
  const confirmed = analysis.items.filter((i) => i.classification === 'CONFIRMED' && !i.excluded)
  const excluded = analysis.items.filter((i) => i.classification === 'CONFIRMED' && i.excluded)
  const unclear = analysis.items.filter((i) => i.classification === 'UNCLEAR')
  const waiting = [...confirmed, ...excluded].filter((i) => i.review.status === 'PENDING').length

  if (analysis.items.length === 0 && analysis.contradictions.length === 0) {
    return (
      <p className="empty">
        No scope items were found in this message. That doesn’t mean the client asked for nothing,
        so read it yourself. The next step lists what to ask them.
      </p>
    )
  }

  return (
    <>
      {analysis.contradictions.length > 0 && (
        <section className="group">
          <div className="group-head n-pink">
            <h2>The client contradicts themselves</h2>
          </div>
          {analysis.contradictions.map((conflict) => (
            <article key={conflict.id} className="item">
              <h3>{conflict.question}</h3>
              <div className="versus">
                {conflict.statements.map((s) => (
                  <button
                    key={`${s.source_id}-${s.start}`}
                    type="button"
                    onClick={() =>
                      props.onShowSpan({ sourceId: s.source_id, start: s.start, end: s.end })
                    }
                  >
                    “{s.quote}”
                  </button>
                ))}
              </div>
              <AnswerForm
                target={{ contradiction_id: conflict.id }}
                busy={props.busyAnswerKey === conflict.id}
                onAnswer={props.onAnswer}
              />
            </article>
          ))}
        </section>
      )}

      {confirmed.length + excluded.length > 0 && (
        <section className="group">
          <div className="group-head n-blue">
            <h2>The client said this</h2>
            {waiting > 1 && (
              <button
                type="button"
                className="btn"
                disabled={props.bulkApproving}
                onClick={props.onApproveAll}
              >
                {props.bulkApproving ? 'Approving…' : `Approve all ${waiting}`}
              </button>
            )}
          </div>
          {[...confirmed, ...excluded].map((item) => (
            <ItemRow key={item.id} item={item} {...props} />
          ))}
        </section>
      )}

      {unclear.length > 0 && (
        <section className="group">
          <div className="group-head n-canary">
            <h2>Not clear enough to quote</h2>
          </div>
          {unclear.map((item) => (
            <ItemRow key={item.id} item={item} {...props} />
          ))}
        </section>
      )}
    </>
  )
}

const STATE: Record<ReviewStatus, string> = {
  PENDING: '',
  APPROVED: 'Approved',
  REJECTED: 'Left out',
  NEEDS_REVISION: 'Needs rewording',
}

function ItemRow({
  item,
  activeItemId,
  busyItemId,
  onSelectItem,
  onReview,
  onEdit,
}: ScopeStepProps & { item: Item }) {
  const [editing, setEditing] = useState(false)
  const [title, setTitle] = useState(item.title)
  const busy = busyItemId === item.id
  const confirmed = item.classification === 'CONFIRMED'
  const status = item.review.status
  const name = item.topic ? `${item.topic}: ${item.title}` : item.title
  const set = (next: ReviewStatus) => void onReview(item.id, next, item.revision)

  async function save(event: React.FormEvent) {
    event.preventDefault()
    if (!title.trim()) return
    // The old description may contradict the new title, so the title stands alone.
    const description = title.trim() === item.title ? item.description : ''
    if (await onEdit(item.id, item.revision, title.trim(), description)) setEditing(false)
  }

  return (
    <article
      id={`item-${item.id}`}
      tabIndex={-1}
      className={`item${activeItemId === item.id ? ' on' : ''}${status === 'REJECTED' ? ' off' : ''}`}
      onMouseEnter={() => onSelectItem(item.id)}
      onMouseLeave={() => onSelectItem(null)}
      onFocus={() => onSelectItem(item.id)}
    >
      {editing ? (
        <form onSubmit={save}>
          <label>
            Wording
            <input
              className="field"
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              maxLength={200}
              autoFocus
            />
          </label>
          <div className="row">
            <button type="submit" className="btn btn-main" disabled={busy || !title.trim()}>
              Save and check again
            </button>
            <button type="button" className="link" onClick={() => setEditing(false)}>
              Cancel
            </button>
          </div>
        </form>
      ) : (
        <div className="item-top">
          <h3>{name}</h3>
          <span className={`state${status === 'APPROVED' ? ' yes' : ' soft'}`}>
            {STATE[status]}
          </span>
        </div>
      )}

      {item.excluded && <p className="small">The client does not want this.</p>}
      {item.responsibility === 'client' && <p className="small">The client provides this.</p>}

      {item.evidence.length > 0 ? (
        item.evidence.map((e) => (
          <p key={`${e.source_id}-${e.start}-${e.end}`} className="words">
            “{e.quote}”
          </p>
        ))
      ) : (
        <p className="why">No words from the client support this. The AI suggested it.</p>
      )}

      {item.evidence.length > 0 &&
        item.findings.map((f) => (
          <p key={`${f.rule_id}-${f.trigger}`} className="why">
            {f.explanation}
          </p>
        ))}

      <div className="row">
        {confirmed && status !== 'APPROVED' && (
          <button
            type="button"
            className="btn btn-main"
            disabled={busy}
            onClick={() => set('APPROVED')}
          >
            Approve
          </button>
        )}
        {status === 'PENDING' ? (
          <button type="button" className="link" disabled={busy} onClick={() => set('REJECTED')}>
            Leave out
          </button>
        ) : (
          <button type="button" className="link" disabled={busy} onClick={() => set('PENDING')}>
            Undo
          </button>
        )}
        {!editing && (
          <button
            type="button"
            className="link"
            onClick={() => {
              setTitle(item.title)
              setEditing(true)
            }}
          >
            Reword
          </button>
        )}
      </div>

      <details>
        <summary className="small">
          {item.findings.length > 0
            ? `Why: failed ${item.findings.length} of ${item.findings.length + item.rules_passed.length} checks`
            : `Why: passed all ${item.rules_passed.length} checks`}
        </summary>
        {item.findings.length > 0 ? (
          <ul className="small">
            {item.findings.map((f) => (
              <li key={`${f.rule_id}-${f.trigger}`}>
                <b>{f.rule_id}</b> Expected: {f.rule_name.toLowerCase()}. {f.resolution}
              </li>
            ))}
          </ul>
        ) : (
          <p className="small">
            The quote was found word for word, and no negation, condition, vague word, wrong amount
            or conflict was detected. Checks: {item.rules_passed.join(', ')}.
          </p>
        )}
      </details>
    </article>
  )
}
