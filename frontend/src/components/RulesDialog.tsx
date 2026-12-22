import { useState } from 'react'

import { PROJECT_TYPE_LABELS } from '../lib/format'
import type { ProjectType, RulesCatalogueResponse } from '../types/api'
import { Dialog } from './Dialog'

interface RulesDialogProps {
  open: boolean
  rules: RulesCatalogueResponse | null
  loading: boolean
  onClose: () => void
}

export function RulesDialog({ open, rules, loading, onClose }: RulesDialogProps) {
  const [view, setView] = useState<ProjectType | 'checks'>('checks')
  const checklist = rules?.project_types.find((p) => p.project_type === view)

  return (
    <Dialog title="How messages are checked" open={open} onClose={onClose}>
      <p>
        The AI’s suggestions go through fixed checks. A suggestion must pass all of them to count as
        something the client said. Each project type also has a list of decisions you need before
        you can quote.
      </p>
      <p>
        <label>
          Show{' '}
          <select
            className="field"
            style={{ width: 'auto' }}
            value={view}
            onChange={(event) => setView(event.target.value as ProjectType | 'checks')}
          >
            <option value="checks">Checks on every item</option>
            {Object.entries(PROJECT_TYPE_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                Decisions for: {label}
              </option>
            ))}
          </select>
        </label>
      </p>
      {!rules ? (
        <p role="status">
          {loading ? 'Loading…' : 'The list could not be loaded. Close this and try again.'}
        </p>
      ) : view === 'checks' ? (
        <ul className="plain">
          {rules.firewall_rules.map((rule) => (
            <li key={rule.id}>
              <b>{rule.name}</b>
              <p className="soft">
                If not: {rule.resolution} ({rule.id})
              </p>
            </li>
          ))}
        </ul>
      ) : (
        <ul className="plain">
          {checklist?.rules.map((rule) => (
            <li key={rule.id}>
              <b>{rule.question}</b>{' '}
              {rule.priority === 'critical' && <span className="blocks">Blocks your quote</span>}
              <p className="soft">{rule.explanation}</p>
            </li>
          ))}
        </ul>
      )}
    </Dialog>
  )
}
