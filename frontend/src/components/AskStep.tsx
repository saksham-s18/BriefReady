import { copyToClipboard, formatQuestionsEmail, PROJECT_TYPE_LABELS } from '../lib/format'
import type { Analysis } from '../types/api'
import { AnswerForm, type OnAnswer } from './AnswerForm'

interface AskStepProps {
  analysis: Analysis
  busyAnswerKey: string | null
  onAnswer: OnAnswer
  onNotify: (tone: 'success' | 'error', message: string) => void
}

export function AskStep({ analysis, busyAnswerKey, onAnswer, onNotify }: AskStepProps) {
  const { questions, decisions } = analysis
  const settled = decisions.filter((d) => d.status === 'RESOLVED')
  const type = analysis.project_type.value
  const email = formatQuestionsEmail(questions, type ? PROJECT_TYPE_LABELS[type] : '')
  const mailto = `mailto:?subject=${encodeURIComponent('A few questions before I quote')}&body=${encodeURIComponent(email)}`

  async function copy() {
    const ok = await copyToClipboard(email)
    onNotify(ok ? 'success' : 'error', ok ? 'Email copied.' : 'Your browser blocked copying.')
  }

  return (
    <>
      {questions.length === 0 ? (
        <p className="empty">
          {type
            ? 'Nothing left to ask. Go on to the brief.'
            : 'We could not tell what kind of project this is, so there is no question list. Start again and choose the project type.'}
        </p>
      ) : (
        <>
          <div className="row">
            <button type="button" className="btn btn-main" onClick={copy}>
              Copy as an email
            </button>
            <a className="btn" href={mailto}>
              Open in mail app
            </a>
          </div>
          <p className="soft" style={{ marginTop: '0.75rem' }}>
            Most important first. When the client replies, paste each answer below.
          </p>
          <ol>
            {questions.map((q) => {
              const key = q.decision_id ?? q.contradiction_id
              return (
                <li key={q.id} className="item question">
                  <b>{q.rank}</b>
                  <div>
                    <h3>{q.text}</h3>
                    <p className="why">
                      {q.priority === 'critical' && (
                        <span className="blocks">Blocks your quote</span>
                      )}{' '}
                      {q.why}
                    </p>
                    <AnswerForm
                      target={{
                        decision_id: q.decision_id,
                        contradiction_id: q.contradiction_id,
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
    </>
  )
}
