import { CloseIcon } from './Icons'

interface AboutLimitsModalProps {
  open: boolean
  onClose: () => void
}

export function AboutLimitsModal({ open, onClose }: AboutLimitsModalProps) {
  if (!open) return null

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-[2px]"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="about-modal-title"
    >
      <div
        className="flex max-h-[85vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 bg-[#1d1b3f] px-6 py-4 text-white">
          <div>
            <h2 id="about-modal-title" className="font-display text-lg font-bold">
              Responsible Design, Privacy &amp; Honest Limits
            </h2>
            <p className="mt-0.5 text-xs text-indigo-200">
              BriefReady by Team BoringCheese · Evidence-gated project scoping
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1.5 text-indigo-200 hover:bg-white/10 hover:text-white"
          >
            <CloseIcon className="h-5 w-5" />
          </button>
        </div>

        <div className="scrollbar-thin flex-1 space-y-5 overflow-y-auto p-6 text-sm leading-relaxed text-slate-700">
          <section>
            <h3 className="text-xs font-bold tracking-wider text-[#1d1b3f] uppercase">
              How BriefReady works
            </h3>
            <p className="mt-1.5 text-xs text-slate-600">
              <strong>The LLM proposes, the backend validates and decides, and a human reviews.</strong>{' '}
              The language model has no field to mark anything confirmed. Every quote is checked
              against UTF-16 character spans in the verbatim source text, scoped for negations,
              conditions, quantities, responsibilities, contradictions, and prompt injection.
            </p>
          </section>

          <section>
            <h3 className="text-xs font-bold tracking-wider text-[#1d1b3f] uppercase">
              Honest evaluation results (from docs/EVALUATION.md)
            </h3>
            <div className="mt-2 overflow-hidden rounded-xl border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#fbf8f3] text-[11px] font-semibold text-slate-700">
                  <tr>
                    <th className="px-3 py-2">Benchmark</th>
                    <th className="px-3 py-2">Unsupported confirmed</th>
                    <th className="px-3 py-2">False unclear</th>
                    <th className="px-3 py-2">Span validity</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  <tr>
                    <td className="px-3 py-2 font-medium">Unseen Set 2 (28 briefs)</td>
                    <td className="px-3 py-2 font-semibold text-rose-700">20 / 62 (32%)</td>
                    <td className="px-3 py-2">34 / 76 (45%)</td>
                    <td className="px-3 py-2 text-emerald-700">284 / 284 (100%)</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-medium">Unseen Set 1 (28 briefs)</td>
                    <td className="px-3 py-2 font-semibold text-amber-800">11 / 60 (18%)</td>
                    <td className="px-3 py-2">20 / 77 (26%)</td>
                    <td className="px-3 py-2 text-emerald-700">334 / 334 (100%)</td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-medium">Tuned dev set (54 briefs)</td>
                    <td className="px-3 py-2 text-emerald-700">0 / 131 (0%)</td>
                    <td className="px-3 py-2">9 / 170 (5%)</td>
                    <td className="px-3 py-2 text-emerald-700">100%</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p className="mt-2 text-[11px] text-slate-500">
              A matching quote proves the words exist — not that every interpretation is perfect.
              Always review every confirmed item before approving it for export.
            </p>
          </section>

          <section>
            <h3 className="text-xs font-bold tracking-wider text-[#1d1b3f] uppercase">
              Privacy &amp; security design
            </h3>
            <ul className="mt-1.5 list-disc space-y-1 pl-5 text-xs text-slate-600">
              <li>
                <strong>No database in MVP:</strong> Requests are held in server memory only,
                expire after 2 hours, and disappear on restart or when you click <em>Forget</em>.
              </li>
              <li>
                <strong>No secrets in browser:</strong> Only the backend reads{' '}
                <code className="rounded bg-slate-100 px-1">BRIEFREADY_LLM_API_KEY</code> when
                OpenAI mode is enabled (sent with <code className="rounded bg-slate-100 px-1">store=False</code>).
              </li>
              <li>
                <strong>Prompt-injection defense:</strong> Pasted client text is wrapped as data,
                and instruction-like spans fail rule <code className="rounded bg-slate-100 px-1">EV-04</code>.
              </li>
              <li>
                <strong>Safe Markdown exports:</strong> Client text is escaped so HTML and active
                links cannot execute in exported Markdown.
              </li>
              <li>
                <strong>No login in MVP:</strong> Treat the session <code className="rounded bg-slate-100 px-1">analysis_id</code>{' '}
                like a password and do not paste confidential client data until authentication is added.
              </li>
            </ul>
          </section>

          <section className="rounded-xl bg-[#fbf8f3] p-3 text-[11px] text-slate-600">
            <strong>Research references:</strong> Femmer et al. (2017) Requirements Smells · Ji et
            al. (2023) Hallucination Survey · Amershi et al. (CHI 2019) Human-AI Interaction ·
            OWASP Top 10 for LLM Applications.
          </section>
        </div>
      </div>
    </div>
  )
}
