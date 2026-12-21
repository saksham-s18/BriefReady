import { useId, useState } from 'react'

import { Panel } from './Panel'

/**
 * Brief entry area. In M1 the text stays in local component state only:
 * nothing is sent to the backend because the analysis endpoint is not built yet.
 */
export function BriefInputPanel() {
  const [brief, setBrief] = useState('')
  const textareaId = useId()
  const hintId = useId()

  return (
    <Panel title="Client brief" subtitle="Paste the project request exactly as you received it.">
      <label htmlFor={textareaId} className="sr-only">
        Client brief
      </label>
      <textarea
        id={textareaId}
        value={brief}
        onChange={(event) => setBrief(event.target.value)}
        rows={14}
        placeholder="e.g. an email, call notes, or an RFP excerpt…"
        aria-describedby={hintId}
        className="block w-full resize-y rounded-lg border-0 bg-white px-3 py-2.5 font-mono text-sm text-slate-900 ring-1 ring-slate-300 placeholder:text-slate-400 focus:ring-2 focus:ring-teal-600 focus:outline-none"
      />
      <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p id={hintId} className="text-xs text-slate-500">
          {brief.length.toLocaleString()} characters · stays in your browser for now
        </p>
        <button
          type="button"
          disabled
          className="cursor-not-allowed rounded-lg bg-slate-200 px-4 py-2 text-sm font-medium text-slate-500"
          title="Brief analysis is planned for a later milestone"
        >
          Analyze brief — coming soon
        </button>
      </div>
    </Panel>
  )
}
