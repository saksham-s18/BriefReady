import { copyToClipboard, downloadMarkdownFile } from '../lib/format'
import type { Brief, BriefEntry } from '../types/api'

interface BriefStepProps {
  brief: Brief | null
  editing: boolean
  draft: string | null
  onEditing: (editing: boolean) => void
  onDraft: (draft: string | null) => void
  onNotify: (tone: 'success' | 'error', message: string) => void
}

export function BriefStep({
  brief,
  editing,
  draft,
  onEditing,
  onDraft,
  onNotify,
}: BriefStepProps) {
  if (!brief) return <p className="empty">Preparing the brief…</p>
  const text = draft ?? brief.markdown

  async function copy() {
    const ok = await copyToClipboard(text)
    onNotify(ok ? 'success' : 'error', ok ? 'Brief copied.' : 'Your browser blocked copying.')
  }

  return (
    <>
      <div className="row no-print">
        <button type="button" className="btn btn-main" onClick={copy}>
          Copy brief
        </button>
        <button
          type="button"
          className="btn"
          onClick={() => downloadMarkdownFile('project-brief.md', text)}
        >
          Download
        </button>
        <button type="button" className="btn" onClick={() => window.print()}>
          Print or save as PDF
        </button>
        <button type="button" className="link" onClick={() => onEditing(!editing)}>
          {editing ? 'Back to preview' : 'Edit text'}
        </button>
      </div>

      {draft !== null && (
        <p className="notice no-print" style={{ marginTop: '1rem' }}>
          Copy and download use your edited text. Later approvals won’t be added to it.{' '}
          <button type="button" className="link" onClick={() => onDraft(null)}>
            Discard my edits
          </button>
        </p>
      )}

      {editing ? (
        <div className="stack">
          <label className="no-print">
            Brief text (Markdown)
            <textarea
              className="field edit"
              value={text}
              onChange={(event) => onDraft(event.target.value)}
            />
          </label>
          <pre className="print-only">{text}</pre>
        </div>
      ) : (
        <article className="doc">
          <h2>Project brief</h2>
          <p>
            {brief.is_final
              ? 'Every item below was stated by the client and approved.'
              : 'Draft. Open points remain, so don’t treat this as an agreed scope.'}
          </p>
          <Section title="Agreed scope" entries={brief.confirmed} />
          {brief.confirmed.length === 0 && (
            <p style={{ marginTop: '0.6rem' }}>Nothing yet. Approve items in “Check the scope”.</p>
          )}
          <Section title="Not included" entries={brief.excluded} />
          <Section
            title="Still to be confirmed"
            entries={brief.to_be_confirmed}
            note={(id) => {
              const entry = brief.to_be_confirmed.find((e) => e.item_id === id)
              return entry?.reason === 'awaiting_review'
                ? 'Waiting for your approval.'
                : (entry?.notes[0] ?? 'Needs rewording.')
            }}
          />
          {brief.open_questions.length > 0 && (
            <>
              <h3>Questions for the client</h3>
              <ol>
                {brief.open_questions.map((q) => (
                  <li key={q.id}>
                    <b>{q.rank}</b>
                    <span>{q.text}</span>
                  </li>
                ))}
              </ol>
            </>
          )}
        </article>
      )}
    </>
  )
}

function Section({
  title,
  entries,
  note,
}: {
  title: string
  entries: BriefEntry[]
  note?: (itemId: string) => string
}) {
  if (entries.length === 0) return title === 'Agreed scope' ? <h3>{title}</h3> : null
  return (
    <>
      <h3>{title}</h3>
      <ul>
        {entries.map((entry) => (
          <li key={entry.item_id}>
            <b>{entry.topic ? `${entry.topic}: ${entry.title}` : entry.title}</b>
            {note
              ? note(entry.item_id)
              : entry.evidence.map((e) => (
                  <span key={`${e.source_id}-${e.start}`} className="words">
                    “{e.quote}”{' '}
                  </span>
                ))}
          </li>
        ))}
      </ul>
    </>
  )
}
