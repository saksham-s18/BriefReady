import {
  copyToClipboard,
  curly,
  entryName,
  downloadMarkdownFile,
  fileNameFor,
  namedBrief,
} from '../lib/format'
import type { Brief, BriefEntry } from '../types/api'

interface BriefStepProps {
  brief: Brief | null
  /** Supported items the freelancer has not approved yet. */
  waiting: number
  /** Unclear items that are still going to be listed in the brief. */
  unclear: number
  onCheckScope: () => void
  approving: boolean
  onApproveAll: () => void
  name: string
  onName: (name: string) => void
  editing: boolean
  draft: string | null
  onEditing: (editing: boolean) => void
  onDraft: (draft: string | null) => void
  onNotify: (tone: 'success' | 'error', message: string) => void
}

export function BriefStep({
  brief,
  waiting,
  unclear,
  onCheckScope,
  approving,
  onApproveAll,
  name,
  onName,
  editing,
  draft,
  onEditing,
  onDraft,
  onNotify,
}: BriefStepProps) {
  if (!brief) return <p className="empty">Preparing the brief…</p>
  const text = draft ?? namedBrief(brief.markdown, name)

  async function copy() {
    const ok = await copyToClipboard(text)
    onNotify(ok ? 'success' : 'error', ok ? 'Brief copied.' : 'Your browser blocked copying.')
  }

  /** Browsers suggest the page title as the PDF's file name. */
  function print() {
    const title = document.title
    document.title = name.trim() ? `${name.trim()}: project brief` : 'Project brief'
    window.print()
    document.title = title
  }

  return (
    <>
      <label className="no-print name">
        Project or client name
        <input
          className="field"
          value={name}
          onChange={(event) => onName(event.target.value)}
          maxLength={80}
          disabled={draft !== null}
          placeholder="Shown at the top of the brief"
        />
      </label>
      <div className="row no-print">
        <button type="button" className="btn btn-main" onClick={copy}>
          Copy brief
        </button>
        <button
          type="button"
          className="btn"
          onClick={() => downloadMarkdownFile(fileNameFor(name), text)}
        >
          Download
        </button>
        <button type="button" className="btn" onClick={print}>
          Print or save as PDF
        </button>
        <button type="button" className="link" onClick={() => onEditing(!editing)}>
          {editing ? 'Back to preview' : 'Edit text'}
        </button>
      </div>

      {waiting > 0 && (
        <p className="notice no-print" style={{ marginTop: '1rem' }}>
          {waiting === 1
            ? '1 item the client asked for is'
            : `${waiting} items the client asked for are`}{' '}
          not in the agreed scope, because you haven’t approved {waiting === 1 ? 'it' : 'them'} yet.{' '}
          <button type="button" className="link" disabled={approving} onClick={onApproveAll}>
            {approving ? 'Approving…' : `Approve ${waiting === 1 ? 'it' : `all ${waiting}`} now`}
          </button>
        </p>
      )}

      {unclear > 0 && (
        <p className="notice no-print">
          The client will see {unclear === 1 ? '1 unclear item' : `${unclear} unclear items`} under
          “Still to be confirmed”. If the AI misread something, leave it out first.{' '}
          <button type="button" className="link" onClick={onCheckScope}>
            Check them
          </button>
        </p>
      )}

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
          <h2>{name.trim() ? `Project brief: ${name.trim()}` : 'Project brief'}</h2>
          <p>
            {brief.is_final
              ? 'Every item below was stated by the client and approved.'
              : 'Draft. Open points remain, so don’t treat this as an agreed scope.'}
          </p>
          <Section title="Agreed scope" entries={brief.confirmed} />
          {brief.confirmed.length === 0 && (
            <p style={{ marginTop: '0.6rem' }}>Nothing agreed yet.</p>
          )}
          <Section title="Not included" entries={brief.excluded} />
          <Section
            title="Still to be confirmed"
            entries={brief.to_be_confirmed}
            note={(id) => {
              const entry = brief.to_be_confirmed.find((e) => e.item_id === id)
              return entry?.reason === 'awaiting_review'
                ? 'Asked for by the client, not approved yet.'
                : curly(entry?.notes[0] ?? 'Needs rewording.')
            }}
          />
          {brief.open_questions.length > 0 && (
            <>
              <h3>Questions for the client</h3>
              <ol>
                {brief.open_questions.map((q) => (
                  <li key={q.id}>
                    <b>{q.rank}</b>
                    <span>{curly(q.text)}</span>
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
            <b>{entryName(entry)}</b>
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
