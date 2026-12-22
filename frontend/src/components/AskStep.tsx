import { useState } from 'react'

import {
  copyToClipboard,
  curly,
  formatQuestionsEmail,
  loadSentQuestions,
  PROJECT_TYPE_LABELS,
  saveSentQuestions,
} from '../lib/format'
import type { Analysis, Question } from '../types/api'
import { AnswerForm, type OnAnswer } from './AnswerForm'
import { ReplySplitter } from './ReplySplitter'

interface AskStepProps {
  analysis: Analysis
  busyAnswerKey: string | null
  /** Questions the freelancer left out of the email. */
  skipped: ReadonlySet<string>
  onSkipped: (skipped: ReadonlySet<string>) => void
  onAnswer: OnAnswer
  onNotify: (tone: 'success' | 'error', message: string) => void
  onNext: () => void
}

export function AskStep(props: AskStepProps) {
  const { analysis, busyAnswerKey, skipped, onSkipped, onAnswer, onNotify, onNext } = props
  const { questions, decisions } = analysis
  const [sent, setSent] = useState<Question[] | null>(() => loadSentQuestions(analysis.analysis_id))
  const settled = decisions.filter((d) => d.status === 'RESOLVED')
  const type = analysis.project_type.value
  const chosen = questions.filter((q) => !skipped.has(q.id))
  const blocking = questions.filter((q) => q.priority === 'critical')
  const email = formatQuestionsEmail(chosen, type ? PROJECT_TYPE_LABELS[type] : '')
  const mailto = `mailto:?subject=${encodeURIComponent('A few questions before I quote')}&body=${encodeURIComponent(email)}`

  /** Numbers change once answers are saved, so the order that was sent is remembered. */
  function rememberSent() {
    saveSentQuestions(analysis.analysis_id, chosen)
    setSent(chosen)
  }

  async function copy() {
    const ok = await copyToClipboard(email)
    if (ok) rememberSent()
    onNotify(ok ? 'success' : 'error', ok ? 'Email copied.' : 'Your browser blocked copying.')
  }

  function toggle(id: string) {
    const next = new Set(skipped)
    if (!next.delete(id)) next.add(id)
    onSkipped(next)
  }

  return (
    <>
      {questions.length === 0 ? (
        <p className="empty">
          {type
            ? 'Nothing left to ask.'
            : 'We could not tell what kind of project this is, so there is no question list. Choose the project type at the top of the page.'}
        </p>
      ) : (
        <>
          <div className="row">
            <button
              type="button"
              className="btn btn-main"
              onClick={copy}
              disabled={chosen.length === 0}
            >
              Copy {chosen.length === 1 ? '1 question' : `${chosen.length} questions`} as an email
            </button>
            {chosen.length > 0 && (
              <a className="btn" href={mailto} onClick={rememberSent}>
                Open in mail app
              </a>
            )}
          </div>
          <p className="soft" style={{ marginTop: '0.75rem' }}>
            Most important first. Untick what you don’t want to ask.{' '}
            {chosen.length < questions.length ? (
              <button type="button" className="link" onClick={() => onSkipped(new Set())}>
                Tick all
              </button>
            ) : (
              blocking.length > 0 &&
              blocking.length < questions.length && (
                <button
                  type="button"
                  className="link"
                  onClick={() =>
                    onSkipped(
                      new Set(questions.filter((q) => q.priority !== 'critical').map((q) => q.id)),
                    )
                  }
                >
                  Ask only the {blocking.length} that block your quote
                </button>
              )
            )}
          </p>

          <ReplySplitter asked={sent ?? chosen} open={questions} onAnswer={onAnswer} />

          <ol>
            {questions.map((q) => {
              const key = q.decision_id ?? q.contradiction_id ?? q.item_id
              const number = chosen.indexOf(q) + 1
              return (
                <li key={q.id} id={q.id} className={`item question${number ? '' : ' unasked'}`}>
                  <label className="tick">
                    <input
                      type="checkbox"
                      checked={number > 0}
                      onChange={() => toggle(q.id)}
                      aria-label={`Include in the email: ${q.text}`}
                    />
                    <b>{number || ''}</b>
                  </label>
                  <div>
                    <h3>{curly(q.text)}</h3>
                    <p className="why">
                      {q.priority === 'critical' && (
                        <span className="blocks">Blocks your quote</span>
                      )}{' '}
                      {curly(q.why)}
                    </p>
                    <AnswerForm
                      target={{
                        decision_id: q.decision_id,
                        contradiction_id: q.contradiction_id,
                        item_id: q.item_id,
                      }}
                      busy={busyAnswerKey !== null && busyAnswerKey === key}
                      onAnswer={onAnswer}
                    />
                  </div>
                </li>
              )
            })}
          </ol>
        </>
      )}

      {settled.length > 0 && (
        <details>
          <summary>Already answered ({settled.length})</summary>
          <ul>
            {settled.map((d) => (
              <li key={d.id} className="item">
                <h3>{d.name}</h3>
                {d.evidence.map((e) => (
                  <p key={`${e.source_id}-${e.start}`} className="words">
                    “{e.quote}”
                  </p>
                ))}
              </li>
            ))}
          </ul>
        </details>
      )}

      <div className="next">
        <button type="button" className="btn" onClick={onNext}>
          Next: see the brief
        </button>
      </div>
    </>
  )
}
