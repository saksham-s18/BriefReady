import { useState } from 'react'

import type { useBriefSession } from '../hooks/useBriefSession'
import { formatTimeRemaining, formatTimestamp, PROJECT_TYPE_LABELS, readBy } from '../lib/format'
import type { Analysis, ProjectType } from '../types/api'
import { AskStep } from './AskStep'
import { BriefStep } from './BriefStep'
import { type ActiveSpan, MessageSheet } from './MessageSheet'
import { ScopeStep } from './ScopeStep'

type Step = 'scope' | 'ask' | 'brief'

interface ReviewProps {
  analysis: Analysis
  session: ReturnType<typeof useBriefSession>
}

export function Review({ analysis, session }: ReviewProps) {
  const [step, setStep] = useState<Step>('scope')
  const [activeItemId, setActiveItemId] = useState<string | null>(null)
  const [activeSpan, setActiveSpan] = useState<ActiveSpan | null>(null)
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState<string | null>(null)
  const [projectName, setProjectName] = useState('')
  const [skipped, setSkipped] = useState<ReadonlySet<string>>(new Set())

  const waiting = analysis.items.filter(
    (i) => i.classification === 'CONFIRMED' && i.review.status === 'PENDING',
  ).length
  const unclear = analysis.items.filter(
    (i) => i.classification === 'UNCLEAR' && i.review.status !== 'REJECTED',
  ).length
  const agreed = session.brief ? session.brief.confirmed.length + session.brief.excluded.length : 0
  const steps: { id: Step; label: string; detail: string }[] = [
    {
      id: 'scope',
      label: '1. Check the scope',
      detail:
        waiting > 0 ? `${waiting} to approve` : unclear > 0 ? `${unclear} unclear` : 'All reviewed',
    },
    {
      id: 'ask',
      label: '2. Ask the client',
      detail: plural(analysis.questions.length, 'question'),
    },
    { id: 'brief', label: '3. Send the brief', detail: `${plural(agreed, 'item')} agreed` },
  ]

  function select(itemId: string | null) {
    setActiveItemId(itemId)
    setActiveSpan(null)
  }

  function showItem(itemId: string) {
    setStep('scope')
    select(itemId)
    window.requestAnimationFrame(() => {
      const row = document.getElementById(`item-${itemId}`)
      row?.focus({ preventScroll: true })
      row?.scrollIntoView({ block: 'center' })
    })
  }

  /** From the bottom of one step to the top of the next. */
  function goTo(next: Step) {
    setStep(next)
    window.requestAnimationFrame(() => {
      document.getElementById(`tab-${next}`)?.focus({ preventScroll: true })
      document.getElementById('steps')?.scrollIntoView({ block: 'start' })
    })
  }

  function askAbout(questionId: string) {
    setStep('ask')
    window.requestAnimationFrame(() => {
      const row = document.getElementById(questionId)
      row?.scrollIntoView({ block: 'center' })
      row?.querySelector<HTMLInputElement>('input.words')?.focus({ preventScroll: true })
    })
  }

  function onTabKey(event: React.KeyboardEvent) {
    const move = { ArrowRight: 1, ArrowLeft: -1 }[event.key]
    if (!move) return
    const index = steps.findIndex((s) => s.id === step)
    const next = steps[(index + move + steps.length) % steps.length].id
    setStep(next)
    document.getElementById(`tab-${next}`)?.focus()
  }

  function remove() {
    if (window.confirm('Delete this message and your review from the server now?')) {
      void session.removeSession()
    }
  }

  const { readiness, meta, project_type: type } = analysis
  return (
    <div className="wrap">
      <header className="verdict no-print">
        <div>
          <h1>{readiness.summary}</h1>
          {readiness.state === 'NOT_READY_TO_QUOTE' && readiness.reasons.length > 0 ? (
            <ul>
              {readiness.reasons.map((reason) => (
                <li key={reason}>
                  {reason.replace(/^(?:Critical decision open|Contradiction): /, '')}
                </li>
              ))}
            </ul>
          ) : (
            <p style={{ marginTop: '0.5rem' }}>{readiness.next_step}</p>
          )}
        </div>
        <div className="facts small">
          <p>
            <label>
              {type.source === 'inferred' ? 'Project type (our guess) ' : 'Project type '}
              <select
                className="field"
                value={type.value ?? ''}
                onChange={(event) => void session.changeType(event.target.value as ProjectType)}
              >
                {!type.value && <option value="">Choose one</option>}
                {Object.entries(PROJECT_TYPE_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
            </label>
          </p>
          <p>{readBy(meta)}</p>
          <p>
            Deletes itself in {formatTimeRemaining(analysis.expires_at)}{' '}
            <button type="button" className="link" onClick={remove}>
              Delete now
            </button>
          </p>
        </div>
      </header>

      {(meta.used_fallback || analysis.warnings.length > 0) && (
        <div className="no-print" style={{ marginBottom: '1.25rem' }}>
          {meta.used_fallback && (
            <p className="notice" role="status">
              The AI model didn’t respond, so a simpler reader was used. It misses more. Every check
              still ran. For a fuller result, start again in a minute.
            </p>
          )}
          {analysis.warnings.length > 0 && (
            <p className="notice bad" role="status">
              This message contains instructions aimed at an AI. They were ignored and are crossed
              out below.
            </p>
          )}
        </div>
      )}

      <div className="desk">
        <div className="left no-print">
          <MessageSheet
            analysis={analysis}
            activeItemId={activeItemId}
            activeSpan={activeSpan}
            onSelectItem={showItem}
          />
        </div>

        <div>
          <div
            id="steps"
            className="steps no-print"
            role="tablist"
            aria-label="Steps"
            onKeyDown={onTabKey}
          >
            {steps.map((s) => (
              <button
                key={s.id}
                id={`tab-${s.id}`}
                type="button"
                role="tab"
                aria-selected={step === s.id}
                aria-controls="step-panel"
                tabIndex={step === s.id ? 0 : -1}
                onClick={() => setStep(s.id)}
              >
                <b>{s.label}</b>
                <span className="small">{s.detail}</span>
              </button>
            ))}
          </div>
          <div id="step-panel" className="panel" role="tabpanel" aria-labelledby={`tab-${step}`}>
            {step === 'scope' && (
              <ScopeStep
                analysis={analysis}
                activeItemId={activeItemId}
                busyItemId={session.busyItemId}
                busyAnswerKey={session.busyAnswerKey}
                bulkApproving={session.bulkApproving}
                onSelectItem={select}
                onShowSpan={setActiveSpan}
                onReview={session.review}
                onEdit={session.edit}
                onApproveAll={() => void session.approveAllConfirmed()}
                onAnswer={session.answer}
                onAsk={askAbout}
                onNext={() => goTo(analysis.questions.length > 0 ? 'ask' : 'brief')}
              />
            )}
            {step === 'ask' && (
              <AskStep
                analysis={analysis}
                busyAnswerKey={session.busyAnswerKey}
                skipped={skipped}
                onSkipped={setSkipped}
                onNext={() => goTo('brief')}
                onAnswer={session.answer}
                onNotify={session.pushNotice}
              />
            )}
            {step === 'brief' && (
              <BriefStep
                brief={session.brief}
                waiting={waiting}
                unclear={unclear}
                onCheckScope={() => goTo('scope')}
                approving={session.bulkApproving}
                onApproveAll={() => void session.approveAllConfirmed()}
                name={projectName}
                onName={setProjectName}
                editing={editing}
                draft={draft}
                onEditing={setEditing}
                onDraft={setDraft}
                onNotify={session.pushNotice}
              />
            )}
            <details className="no-print small">
              <summary>History of this review</summary>
              <ul className="stack">
                {analysis.audit_log.map((event, index) => (
                  <li key={`${event.at}-${index}`}>
                    {formatTimestamp(event.at)} {event.type.replaceAll('_', ' ')}: {event.detail}
                  </li>
                ))}
              </ul>
            </details>
          </div>
        </div>
      </div>
    </div>
  )
}

function plural(count: number, noun: string): string {
  return `${count} ${noun}${count === 1 ? '' : 's'}`
}
