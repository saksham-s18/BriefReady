import { Panel } from './Panel'

const PIPELINE_STEPS = [
  {
    title: 'LLM proposes',
    body: 'A language model drafts candidate scope items from your brief.',
  },
  {
    title: 'Backend validates',
    body: 'Each item must cite evidence from the brief; unsupported items are flagged, not shown as fact.',
  },
  {
    title: 'You review',
    body: 'You accept, edit, or reject every item before anything becomes part of the scope.',
  },
] as const

/** Empty state for the analysis output. No results are produced in M1. */
export function ResultsPanel() {
  return (
    <Panel title="Scope review" subtitle="No analysis yet.">
      <div className="rounded-lg border border-dashed border-slate-300 px-4 py-8 text-center">
        <p className="text-sm font-medium text-slate-700">Analysis results will appear here</p>
        <p className="mx-auto mt-1 max-w-sm text-sm text-slate-500">
          Brief analysis is not available in this build. It is planned for a later milestone.
        </p>
      </div>

      <h3 className="mt-6 text-xs font-semibold tracking-wide text-slate-500 uppercase">
        How it is designed to work
      </h3>
      <ol className="mt-3 space-y-3">
        {PIPELINE_STEPS.map((step, index) => (
          <li key={step.title} className="flex gap-3">
            <span
              className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-teal-50 text-xs font-semibold text-teal-700 ring-1 ring-teal-200"
              aria-hidden="true"
            >
              {index + 1}
            </span>
            <div>
              <p className="text-sm font-medium text-slate-800">{step.title}</p>
              <p className="text-sm text-slate-500">{step.body}</p>
            </div>
          </li>
        ))}
      </ol>
    </Panel>
  )
}
