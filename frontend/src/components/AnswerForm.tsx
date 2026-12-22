import { useId, useState } from 'react'

import type { AnswerTarget } from '../hooks/useBriefSession'
import { curly } from '../lib/format'
import type { AnswerResult } from '../types/api'

export type OnAnswer = (
  text: string,
  target: AnswerTarget,
  options?: { quiet?: boolean },
) => Promise<AnswerResult | null>

/** Records the client's reply. It becomes a new source and goes through the same checks. */
export function AnswerForm({
  target,
  busy,
  onAnswer,
}: {
  target: AnswerTarget
  busy: boolean
  onAnswer: OnAnswer
}) {
  const [text, setText] = useState('')
  const [problem, setProblem] = useState<string | null>(null)
  const id = useId()

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    if (!text.trim()) return
    const result = await onAnswer(text.trim(), target)
    if (!result) return
    setProblem(result.settled ? null : result.reason)
    if (result.settled) setText('')
  }

  return (
    <form onSubmit={submit}>
      <label htmlFor={id} className="sr-only">
        Client’s reply
      </label>
      <div className="row" style={{ flexWrap: 'nowrap' }}>
        <input
          id={id}
          className="field words"
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={2000}
          placeholder="Paste the client’s reply"
        />
        <button type="submit" className="btn" disabled={busy || !text.trim()}>
          Save
        </button>
      </div>
      {problem && (
        <p className="notice" role="status">
          Saved, but this is still open. {curly(problem)}
        </p>
      )}
    </form>
  )
}
