import { useId, useState } from 'react'

import { describeApiError } from '../hooks/useBriefSession'
import { PROJECT_TYPE_LABELS } from '../lib/format'
import type { ProjectType, SampleBrief } from '../types/api'
import {
  AlertTriangleIcon,
  ArrowRightIcon,
  RefreshIcon,
  ShieldCheckIcon,
  SparklesIcon,
  SpinnerIcon,
} from './Icons'

interface IntakeViewProps {
  samples: SampleBrief[]
  loadingSamples: boolean
  analyzing: boolean
  error: Error | null
  onClearError: () => void
  onReloadSamples: () => void
  onAnalyze: (brief: string, projectType: ProjectType | null) => Promise<boolean>
  onCancel: () => void
  onOpenRules: () => void
}

const MAX_BRIEF_CHARS = 20_000

const PROJECT_TYPE_OPTIONS: { value: ProjectType | ''; label: string; hint: string }[] = [
  { value: '', label: 'Auto-detect', hint: 'Let backend infer from text' },
  { value: 'website', label: 'Website', hint: 'Marketing, bakery, business sites' },
  { value: 'branding', label: 'Branding', hint: 'Logo, packaging, visual identity' },
  { value: 'web_app', label: 'Web App', hint: 'Dashboards, SaaS, portals' },
]

export function IntakeView({
  samples,
  loadingSamples,
  analyzing,
  error,
  onClearError,
  onReloadSamples,
  onAnalyze,
  onCancel,
  onOpenRules,
}: IntakeViewProps) {
  const [brief, setBrief] = useState('')
  const [projectType, setProjectType] = useState<ProjectType | ''>('')
  const textareaId = useId()
  const hintId = useId()

  const trimmedLength = brief.trim().length
  const overLimit = brief.length > MAX_BRIEF_CHARS
  const canSubmit = trimmedLength > 0 && !overLimit && !analyzing

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault()
    if (!canSubmit) return
    await onAnalyze(brief, projectType || null)
  }

  function loadSample(sample: SampleBrief) {
    onClearError()
    setBrief(sample.brief)
    setProjectType(sample.project_type)
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:py-10">
      {/* Hero section matching PDF page 1 aesthetic */}
      <section className="relative overflow-hidden rounded-3xl bg-[#1d1b3f] px-6 py-8 text-white shadow-xl sm:px-10 sm:py-10">
        <div
          className="pointer-events-none absolute -top-24 -right-24 h-72 w-72 rounded-full bg-[#f2b949]/15 blur-3xl"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute -bottom-24 left-12 h-60 w-60 rounded-full bg-teal-400/10 blur-3xl"
          aria-hidden="true"
        />
        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-2 rounded-full bg-[#f2b949] px-3 py-1 text-[11px] font-bold tracking-wider text-[#1d1b3f] uppercase">
              Evidence-gated project scoping
            </span>
            <h1 className="font-display mt-4 text-3xl leading-tight font-bold tracking-tight sm:text-4xl lg:text-[2.65rem]">
              Turn a client brief into a{' '}
              <span className="text-[#f2b949] underline decoration-[#f2b949]/60 decoration-2 underline-offset-8">
                scope you can defend.
              </span>
            </h1>
            <p className="mt-4 text-sm leading-relaxed text-indigo-100/90 sm:text-base">
              Paste a WhatsApp message, email, or RFP excerpt. BriefReady separates what the client
              actually said from what is still fuzzy or missing — before anyone commits to the
              work.
            </p>
            <div className="mt-5 flex flex-wrap items-center gap-2 text-xs font-bold tracking-wide">
              <span className="rounded-full bg-[#dcfce7] px-3 py-1 text-[#065f46]">CONFIRMED</span>
              <span className="rounded-full bg-[#fef3c7] px-3 py-1 text-[#92400e]">UNCLEAR</span>
              <span className="rounded-full bg-[#ffe4e6] px-3 py-1 text-[#9f1239]">MISSING</span>
              <span className="ml-1 font-normal text-indigo-200/85">
                No requirement without evidence. No missing decision without a reason.
              </span>
            </div>
          </div>

          <div className="shrink-0 rounded-2xl border border-white/10 bg-[#272552]/90 p-5 text-xs text-indigo-100 lg:w-72">
            <p className="font-semibold tracking-wider text-[#f2b949] uppercase">Core pipeline</p>
            <ol className="mt-3 space-y-2.5">
              <li className="flex items-start gap-2.5">
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-indigo-500/30 font-bold text-white">
                  1
                </span>
                <span>
                  <strong className="text-white">LLM proposes</strong> candidate scope items with
                  quotes
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-teal-500/30 font-bold text-white">
                  2
                </span>
                <span>
                  <strong className="text-white">Firewall validates</strong> spans, negations,
                  amounts &amp; conflicts
                </span>
              </li>
              <li className="flex items-start gap-2.5">
                <span className="flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-amber-500/30 font-bold text-white">
                  3
                </span>
                <span>
                  <strong className="text-white">You review</strong> before anything enters the
                  final brief
                </span>
              </li>
            </ol>
          </div>
        </div>
      </section>

      {/* Main intake form + samples grid */}
      <div className="mt-8 grid gap-6 lg:grid-cols-12">
        <form
          onSubmit={handleSubmit}
          className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm sm:p-6 lg:col-span-8"
        >
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div>
              <h2 className="text-lg font-semibold text-[#1d1b3f]">Paste client request</h2>
              <p className="mt-0.5 text-sm text-slate-500">
                Original wording is preserved verbatim and never altered.
              </p>
            </div>
            {brief && (
              <button
                type="button"
                onClick={() => {
                  setBrief('')
                  onClearError()
                }}
                className="text-xs font-medium text-slate-500 underline underline-offset-2 hover:text-slate-800"
              >
                Clear text
              </button>
            )}
          </div>

          {error && (
            <div
              role="alert"
              className="mt-4 flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-3 text-sm text-rose-900"
            >
              <AlertTriangleIcon className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
              <div className="flex-1">
                <p className="font-medium">Could not analyze brief</p>
                <p className="mt-0.5 text-rose-800">{describeApiError(error)}</p>
              </div>
              <button
                type="button"
                onClick={onClearError}
                className="text-xs font-semibold text-rose-700 hover:underline"
              >
                Dismiss
              </button>
            </div>
          )}

          <label htmlFor={textareaId} className="sr-only">
            Client brief
          </label>
          <textarea
            id={textareaId}
            value={brief}
            onChange={(event) => setBrief(event.target.value)}
            rows={10}
            aria-describedby={hintId}
            placeholder="e.g. Build a modern website quickly for my bakery. It should have payment integration. Maybe a mobile application later."
            className="mt-4 block w-full resize-y rounded-xl border-0 bg-[#fbf8f3]/70 px-4 py-3 font-mono text-sm leading-relaxed text-slate-900 ring-1 ring-slate-300 placeholder:text-slate-400 focus:bg-white focus:ring-2 focus:ring-[#1d1b3f] focus:outline-none"
          />

          <div className="mt-4">
            <p className="text-xs font-semibold tracking-wide text-slate-500 uppercase">
              Project type checklist
            </p>
            <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {PROJECT_TYPE_OPTIONS.map((option) => {
                const selected = projectType === option.value
                return (
                  <button
                    key={option.label}
                    type="button"
                    onClick={() => setProjectType(option.value)}
                    className={`rounded-xl px-3 py-2 text-left transition ${
                      selected
                        ? 'bg-[#1d1b3f] text-white shadow-sm ring-1 ring-[#1d1b3f]'
                        : 'bg-slate-50 text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100'
                    }`}
                  >
                    <span className="block text-xs font-semibold">{option.label}</span>
                    <span
                      className={`mt-0.5 block text-[11px] ${
                        selected ? 'text-indigo-200' : 'text-slate-500'
                      }`}
                    >
                      {option.hint}
                    </span>
                  </button>
                )
              })}
            </div>
          </div>

          <div className="mt-5 flex flex-col gap-3 border-t border-slate-100 pt-4 sm:flex-row sm:items-center sm:justify-between">
            <p
              id={hintId}
              className={`text-xs ${overLimit ? 'font-semibold text-rose-600' : 'text-slate-500'}`}
            >
              {brief.length.toLocaleString()} / {MAX_BRIEF_CHARS.toLocaleString()} characters ·
              Processed in memory, never stored in a database
            </p>

            <div className="flex items-center gap-2">
              {analyzing && (
                <button
                  type="button"
                  onClick={onCancel}
                  className="rounded-xl px-4 py-2.5 text-sm font-medium text-slate-700 ring-1 ring-slate-300 transition hover:bg-slate-100"
                >
                  Cancel
                </button>
              )}
              <button
                type="submit"
                disabled={!canSubmit}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#1d1b3f] px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#2a2757] disabled:cursor-not-allowed disabled:bg-slate-300 disabled:text-slate-500"
              >
                {analyzing ? (
                  <>
                    <SpinnerIcon className="h-4 w-4" />
                    <span>Analyzing brief…</span>
                  </>
                ) : (
                  <>
                    <SparklesIcon className="h-4 w-4 text-[#f2b949]" />
                    <span>Analyze brief</span>
                    <ArrowRightIcon className="h-4 w-4" />
                  </>
                )}
              </button>
            </div>
          </div>
        </form>

        {/* Right column: sample briefs */}
        <aside className="flex flex-col gap-4 lg:col-span-4">
          <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="text-base font-semibold text-[#1d1b3f]">Try a sample brief</h2>
                <p className="text-xs text-slate-500">
                  Shows the firewall catching real mistakes offline.
                </p>
              </div>
              <button
                type="button"
                onClick={onReloadSamples}
                aria-label="Reload sample briefs"
                className="rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-100 hover:text-slate-700"
              >
                <RefreshIcon className="h-4 w-4" />
              </button>
            </div>

            {loadingSamples ? (
              <div className="mt-4 space-y-2.5">
                {[1, 2, 3].map((i) => (
                  <div key={i} className="h-20 animate-pulse rounded-xl bg-slate-100" />
                ))}
              </div>
            ) : samples.length === 0 ? (
              <div className="mt-4 rounded-xl border border-dashed border-slate-300 p-4 text-center text-xs text-slate-500">
                Could not load samples from the backend. Ensure the API server is running and click
                refresh.
              </div>
            ) : (
              <ul className="mt-4 space-y-2.5">
                {samples.map((sample) => (
                  <li key={sample.id}>
                    <button
                      type="button"
                      onClick={() => loadSample(sample)}
                      className="group w-full rounded-xl border border-slate-200 bg-[#fbf8f3]/70 p-3 text-left transition hover:border-[#1d1b3f]/40 hover:bg-white hover:shadow-sm"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-[#1d1b3f] group-hover:text-indigo-900">
                          {sample.title}
                        </span>
                        <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold tracking-wide text-indigo-700 uppercase">
                          {PROJECT_TYPE_LABELS[sample.project_type]}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-500">
                        {sample.brief}
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="rounded-2xl border border-amber-200/80 bg-[#fff9ec] p-4 text-xs leading-relaxed text-amber-950">
            <div className="flex items-start gap-2.5">
              <ShieldCheckIcon className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
              <div>
                <p className="font-semibold">Built for honest scoping</p>
                <p className="mt-1 text-amber-900/85">
                  Every verdict comes from deterministic firewall rules — never from the model
                  alone. Still, a matching quote proves words exist, not that every nuance is
                  captured. You always have the final say.
                </p>
                <button
                  type="button"
                  onClick={onOpenRules}
                  className="mt-2 font-semibold text-[#1d1b3f] underline underline-offset-2 hover:text-indigo-700"
                >
                  Inspect all project-type checklists &amp; 19 firewall rules →
                </button>
              </div>
            </div>
          </div>
        </aside>
      </div>
    </div>
  )
}
