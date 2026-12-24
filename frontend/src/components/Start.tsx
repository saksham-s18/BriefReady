import { useId, useState } from 'react'

import { describeApiError } from '../hooks/useBriefSession'
import { PROJECT_TYPE_LABELS } from '../lib/format'
import type { ProjectType, SampleBrief } from '../types/api'

const MAX_BRIEF_CHARS = 20_000
const EXAMPLE_ID = 'website-quick-bakery'
const DEMO_URL =
  'https://drive.google.com/file/d/1iYcZjXxG9FLAZb9A4yAzLnAyHB_wj8UB/view?usp=sharing'

interface StartProps {
  samples: SampleBrief[]
  initialText: string
  error: Error | null
  onAnalyze: (brief: string, projectType: ProjectType | null) => void
}

export function Start({ samples, initialText, error, onAnalyze }: StartProps) {
  const [text, setText] = useState(initialText)
  const [projectType, setProjectType] = useState<ProjectType | ''>('')
  const textId = useId()
  const hintId = useId()
  const typeId = useId()
  const tooLong = text.length > MAX_BRIEF_CHARS
  const example = samples.find((sample) => sample.id === EXAMPLE_ID)

  function submit(event: React.FormEvent) {
    event.preventDefault()
    if (text.trim() && !tooLong) onAnalyze(text, projectType || null)
  }

  return (
    <>
      <div className="wrap start">
        <section>
          <h1>Know what the client said before you quote</h1>
          <p className="lede">
            Paste their message. BriefReady marks what they firmly asked for, what is too vague to
            price, and what they forgot to tell you.
          </p>

          <form className="paste" onSubmit={submit}>
            {error && (
              <p className="notice bad" role="alert">
                {describeApiError(error)}
              </p>
            )}
            <label htmlFor={textId}>Client’s message</label>
            <textarea
              id={textId}
              className="field"
              value={text}
              onChange={(event) => setText(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && (event.ctrlKey || event.metaKey)) {
                  event.currentTarget.form?.requestSubmit()
                }
              }}
              aria-describedby={hintId}
              aria-invalid={tooLong}
              placeholder="An email, chat message or call notes"
            />
            <p id={hintId} className="small soft">
              {tooLong
                ? `Too long by ${(text.length - MAX_BRIEF_CHARS).toLocaleString()} characters. Shorten it to continue.`
                : 'Sent to an AI model to be read. Kept for two hours, then deleted. Leave out confidential details.'}
            </p>
            <div className="row">
              <button type="submit" className="btn btn-main" disabled={!text.trim() || tooLong}>
                Check this message
              </button>
              <label htmlFor={typeId} className="sr-only">
                Project type
              </label>
              <select
                id={typeId}
                className="field"
                value={projectType}
                onChange={(event) => setProjectType(event.target.value as ProjectType | '')}
              >
                <option value="">Work out the project type</option>
                {Object.entries(PROJECT_TYPE_LABELS).map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
              <a className="link demo" href={DEMO_URL} target="_blank" rel="noreferrer">
                <svg viewBox="0 0 10 12" aria-hidden="true">
                  <path d="M0 0l10 6-10 6z" />
                </svg>
                Watch the demo (3 min)
                <span className="sr-only">, opens in a new tab</span>
              </a>
            </div>
          </form>

          {samples.length > 0 && (
            <div className="samples">
              <p>No message at hand? Fill in one of these:</p>
              <ul>
                {samples
                  .filter((sample) => sample.id !== EXAMPLE_ID)
                  .map((sample) => (
                    <li key={sample.id}>
                      <button
                        type="button"
                        className="link"
                        onClick={() => {
                          setText(sample.brief)
                          setProjectType(sample.project_type)
                          document.getElementById(textId)?.focus()
                        }}
                      >
                        {sample.title}
                      </button>
                    </li>
                  ))}
              </ul>
            </div>
          )}
        </section>

        <section className="set" aria-label="Example of a checked message">
          <div className="sheet example">
            <p className="message">
              Build a <mark className="m-unclear">modern</mark>{' '}
              <mark className="m-confirmed">website</mark>{' '}
              <mark className="m-unclear">quickly</mark>{' '}
              <mark className="m-confirmed">for my bakery</mark>. It should have{' '}
              <mark className="m-confirmed">payment integration</mark>.{' '}
              <mark className="m-unclear">Maybe a mobile application later.</mark>
            </p>
            <ul className="notes">
              <li className="n-blue">
                <b>Safe to scope</b>
                <span>A bakery website that takes payments</span>
              </li>
              <li className="n-canary">
                <b>Too vague</b>
                <span>What “modern” looks like, when “quickly” is, whether the app is wanted</span>
              </li>
              <li className="n-pink">
                <b>Never mentioned</b>
                <span>How many pages, who writes the text, the budget</span>
              </li>
            </ul>
            {example && (
              <div className="row" style={{ marginTop: '1.25rem' }}>
                <button
                  type="button"
                  className="btn"
                  onClick={() => onAnalyze(example.brief, example.project_type)}
                >
                  Open this example
                </button>
              </div>
            )}
          </div>
        </section>
      </div>

      <section className="promises">
        <div className="wrap">
          <h2>Why you can trust the result, and where you can’t</h2>
          <dl>
            <div>
              <dt>AI suggests. Written rules decide.</dt>
              <dd>
                The AI only lists possible scope items. Nineteen fixed checks then compare each one
                with the client’s words, so the AI can’t mark its own work as correct.
              </dd>
            </div>
            <div>
              <dt>Every item shows its quote</dt>
              <dd>
                If the client’s words don’t back an item up, it can’t be confirmed. Select any item
                to see where it came from.
              </dd>
            </div>
            <div>
              <dt>You approve the scope</dt>
              <dd>
                Nothing is written up as agreed until you approve it. Change the wording and the
                checks run again.
              </dd>
            </div>
          </dl>
          <p className="honest">
            It still makes mistakes. In our last test on messages it had never seen, it wrongly
            confirmed 20 of 62 unsupported items, so read each one before you approve it.
          </p>
        </div>
      </section>
    </>
  )
}
