import { useId, useState } from 'react'

import { curly } from '../lib/format'
import { splitReply } from '../lib/reply'
import type { Question } from '../types/api'
import type { OnAnswer } from './AnswerForm'

interface ReplySplitterProps {
  /** The questions in the order they were numbered in the email. */
  asked: Question[]
  /** The questions that still need an answer. */
  open: Question[]
  onAnswer: OnAnswer
}

/** One pasted email instead of one paste per question. Nothing is saved before it is shown. */
export function ReplySplitter({ asked, open, onAnswer }: ReplySplitterProps) {
  const [reply, setReply] = useState('')
  const [saving, setSaving] = useState(false)
  const [result, setResult] = useState<string | null>(null)
  const id = useId()

  const openIds = new Set(open.map((q) => q.id))
  const matches = splitReply(
    reply,
    asked.map((q) => q.text),
  )
    .map(({ index, answer }) => ({ question: asked[index], number: index + 1, answer }))
    .filter(({ question }) => openIds.has(question.id))

  async function save() {
    setSaving(true)
    let settled = 0
    let stillOpen = 0
    for (const { question, answer } of matches) {
      const saved = await onAnswer(answer.slice(0, 2000), question, { quiet: true })
      if (!saved) break // The failure is already shown; the text stays, so nothing is lost.
      if (saved.settled) settled += 1
      else stillOpen += 1
    }
    setSaving(false)
    if (settled + stillOpen < matches.length) return
    setReply('')
    setResult(
      stillOpen === 0
        ? `Saved. ${settled === 1 ? 'That question is' : `All ${settled} questions are`} settled.`
        : `Saved. ${settled} settled, ${stillOpen} too vague or conflicting to settle, so still listed below.`,
    )
  }

  return (
    <details className="splitter">
      <summary>Got a reply? Paste the whole email</summary>
      <div className="stack">
        <label htmlFor={id} className="small soft">
          Answers are matched by their number, so “2. We will write it” goes to question 2 in your
          email.
        </label>
        <textarea
          id={id}
          className="field words"
          rows={5}
          value={reply}
          onChange={(event) => {
            setReply(event.target.value)
            setResult(null)
          }}
          placeholder={'1. Five pages\n2. We will write the text'}
        />
        {matches.length > 0 && (
          <>
            <ul className="matches">
              {matches.map(({ question, number, answer }) => (
                <li key={question.id}>
                  <b>{number}</b>
                  <div>
                    <p className="small">{curly(question.text)}</p>
                    <p className="words">“{answer}”</p>
                  </div>
                </li>
              ))}
            </ul>
            <div className="row">
              <button type="button" className="btn btn-main" disabled={saving} onClick={save}>
                {saving
                  ? 'Saving…'
                  : `Save ${matches.length === 1 ? '1 answer' : `${matches.length} answers`}`}
              </button>
              <span className="small soft">Check that each answer sits under its question.</span>
            </div>
          </>
        )}
        {reply.trim() !== '' && matches.length === 0 && (
          <p className="notice" role="status">
            No numbered answers to open questions found. Add the question numbers, or paste each
            answer below.
          </p>
        )}
        {result && (
          <p className="notice" role="status">
            {result}
          </p>
        )}
      </div>
    </details>
  )
}
