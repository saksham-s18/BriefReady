import { useState } from 'react'

import { priorityBadge, PROJECT_TYPE_LABELS } from '../lib/format'
import type { ProjectType, RulesCatalogueResponse } from '../types/api'
import { CloseIcon, ShieldCheckIcon, SpinnerIcon } from './Icons'

interface RulesModalProps {
  open: boolean
  rules: RulesCatalogueResponse | null
  loading: boolean
  onClose: () => void
}

export function RulesModal({ open, rules, loading, onClose }: RulesModalProps) {
  const [tab, setTab] = useState<ProjectType | 'firewall'>('website')

  if (!open) return null

  const activeChecklist =
    tab !== 'firewall'
      ? rules?.project_types.find((entry) => entry.project_type === tab)
      : null

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-4 backdrop-blur-[2px]"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="rules-modal-title"
    >
      <div
        className="flex max-h-[85vh] w-full max-w-4xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 bg-[#1d1b3f] px-6 py-4 text-white">
          <div>
            <h2 id="rules-modal-title" className="font-display text-lg font-bold">
              Decision Impact Checklists &amp; Assumption Firewall
            </h2>
            <p className="mt-0.5 text-xs text-indigo-200">
              Live rules loaded from <code className="rounded bg-white/10 px-1">GET /api/v1/rules</code>.
              No arbitrary scores — every flag cites a deterministic rule.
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

        <div className="flex flex-wrap gap-1.5 border-b border-slate-200 bg-[#fbf8f3] px-6 py-3">
          {(['website', 'branding', 'web_app'] as ProjectType[]).map((pt) => {
            const count = rules?.project_types.find((p) => p.project_type === pt)?.rule_count
            return (
              <button
                key={pt}
                type="button"
                onClick={() => setTab(pt)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                  tab === pt
                    ? 'bg-[#1d1b3f] text-white'
                    : 'bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100'
                }`}
              >
                {PROJECT_TYPE_LABELS[pt]}
                {count !== undefined && (
                  <span className="ml-1.5 opacity-75">({count})</span>
                )}
              </button>
            )
          })}
          <button
            type="button"
            onClick={() => setTab('firewall')}
            className={`inline-flex items-center gap-1 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              tab === 'firewall'
                ? 'bg-[#1d1b3f] text-white'
                : 'bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100'
            }`}
          >
            <ShieldCheckIcon className="h-3.5 w-3.5" />
            Firewall Rules
            {rules && <span className="ml-1 opacity-75">({rules.firewall_rules.length})</span>}
          </button>
        </div>

        <div className="scrollbar-thin flex-1 overflow-y-auto p-6">
          {loading ? (
            <div className="flex items-center justify-center gap-2 py-16 text-sm text-slate-500">
              <SpinnerIcon className="h-4 w-4" />
              Loading rules from backend…
            </div>
          ) : !rules ? (
            <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-sm text-slate-500">
              Rules could not be loaded. Make sure the backend API is running.
            </div>
          ) : tab === 'firewall' ? (
            <div className="grid gap-3 sm:grid-cols-2">
              {rules.firewall_rules.map((rule) => (
                <div
                  key={rule.id}
                  className="rounded-xl border border-slate-200 bg-[#fbf8f3]/60 p-3.5"
                >
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-[#1d1b3f] px-2 py-0.5 font-mono text-[11px] font-bold text-[#f2b949]">
                      {rule.id}
                    </span>
                    <span className="text-xs font-semibold text-slate-900">{rule.name}</span>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-600">Resolution: {rule.resolution}</p>
                </div>
              ))}
            </div>
          ) : (
            <div className="space-y-3">
              {activeChecklist?.rules.map((rule) => {
                const pBadge = priorityBadge(rule.priority)
                return (
                  <div
                    key={rule.id}
                    className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-bold text-[#1d1b3f]">
                          {rule.id}
                        </span>
                        <span className="text-sm font-semibold text-[#1d1b3f]">{rule.name}</span>
                        <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${pBadge.className}`}>
                          {pBadge.label}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-1">
                        {rule.impacts.map((impact) => (
                          <span
                            key={impact}
                            className="rounded bg-indigo-50 px-1.5 py-0.5 text-[10px] font-medium text-indigo-700 capitalize"
                          >
                            {impact}
                          </span>
                        ))}
                      </div>
                    </div>
                    <p className="mt-1.5 text-xs text-slate-600">{rule.explanation}</p>
                    <p className="mt-1.5 rounded-lg bg-[#fbf8f3] px-3 py-1.5 text-xs font-medium text-slate-800">
                      Question: {rule.question}
                    </p>
                    <p className="mt-1 text-[11px] text-slate-500">
                      Trigger: {rule.trigger_text} · Resolved when: {rule.resolution_condition}
                    </p>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
