import type {
  Meta,
  Priority,
  ProjectType,
  Question,
  ReadinessState,
  ReviewStatus,
  SourceKind,
} from '../types/api'

export const PROJECT_TYPE_LABELS: Record<ProjectType, string> = {
  website: 'Website',
  branding: 'Branding & Design',
  web_app: 'Small Web App',
}

export function sourceLabel(kind: SourceKind): { label: string; className: string } {
  switch (kind) {
    case 'CLIENT_QUOTE':
      return {
        label: 'CLIENT',
        className: 'bg-emerald-100 text-emerald-800 ring-emerald-200',
      }
    case 'CLIENT_RESPONSE':
      return {
        label: 'CLIENT ANSWER',
        className: 'bg-teal-100 text-teal-800 ring-teal-200',
      }
    case 'HUMAN_EDIT':
      return {
        label: 'HUMAN EDIT',
        className: 'bg-amber-100 text-amber-800 ring-amber-200',
      }
    case 'AI_SUGGESTION':
      return {
        label: 'AI SUGGESTION',
        className: 'bg-indigo-100 text-indigo-800 ring-indigo-200',
      }
    case 'SYSTEM_DERIVED':
    default:
      return {
        label: 'SYSTEM',
        className: 'bg-slate-100 text-slate-700 ring-slate-200',
      }
  }
}

export function proposalSourceBadge(meta: Meta): {
  label: string
  detail: string
  isOffline: boolean
} {
  if (meta.proposal_source.startsWith('sample:')) {
    const id = meta.proposal_source.slice('sample:'.length)
    return {
      label: `Sample replay (${id})`,
      detail: 'No AI model ran. Replaying bundled sample proposals so you can see the firewall in action.',
      isOffline: true,
    }
  }
  if (meta.proposal_source === 'offline_rules') {
    return {
      label: 'Offline rule extractor',
      detail: 'No AI model ran. Candidates were extracted locally by deterministic rules.',
      isOffline: true,
    }
  }
  if (meta.proposal_source === 'openai') {
    return {
      label: meta.model ? `OpenAI · ${meta.model}` : 'OpenAI live extraction',
      detail: 'Proposals drafted by OpenAI (store=False), then verified by deterministic firewall rules.',
      isOffline: false,
    }
  }
  const providerLabels: Record<string, string> = {
    gemini: 'Gemini (Free Tier)',
    groq: 'Groq (Free Tier)',
    openrouter: 'OpenRouter (Free)',
    ollama: 'Ollama (Local Free)',
  }
  if (meta.proposal_source in providerLabels) {
    const name = providerLabels[meta.proposal_source]
    return {
      label: meta.model ? `${name} · ${meta.model}` : name,
      detail: `Proposals drafted by ${name}, then verified by deterministic Assumption Firewall rules.`,
      isOffline: meta.proposal_source === 'ollama',
    }
  }
  return {
    label: meta.proposal_source,
    detail: 'Proposals verified by deterministic firewall rules.',
    isOffline: true,
  }
}

export function priorityBadge(priority: Priority | string): {
  label: string
  className: string
} {
  switch (priority) {
    case 'critical':
      return {
        label: 'High / Critical',
        className: 'bg-rose-100 text-rose-800 ring-rose-200',
      }
    case 'high':
      return {
        label: 'High',
        className: 'bg-amber-100 text-amber-800 ring-amber-200',
      }
    case 'medium':
    default:
      return {
        label: 'Medium',
        className: 'bg-indigo-50 text-indigo-800 ring-indigo-200',
      }
  }
}

export function readinessStyle(state: ReadinessState): {
  label: string
  container: string
  dot: string
  badge: string
} {
  switch (state) {
    case 'READY_FOR_CONFIRMED_SCOPING':
      return {
        label: 'Ready for confirmed scoping',
        container: 'border-emerald-300 bg-emerald-50/90 text-emerald-950',
        dot: 'bg-emerald-500',
        badge: 'bg-emerald-600 text-white',
      }
    case 'READY_FOR_PRELIMINARY_ESTIMATION':
      return {
        label: 'Preliminary estimate only',
        container: 'border-amber-300 bg-amber-50/90 text-amber-950',
        dot: 'bg-amber-500',
        badge: 'bg-amber-500 text-indigo-950',
      }
    case 'NOT_READY_TO_QUOTE':
    default:
      return {
        label: 'Not ready to quote',
        container: 'border-rose-300 bg-rose-50/90 text-rose-950',
        dot: 'bg-rose-500',
        badge: 'bg-rose-600 text-white',
      }
  }
}

export function reviewStatusBadge(status: ReviewStatus): {
  label: string
  className: string
} {
  switch (status) {
    case 'APPROVED':
      return {
        label: 'Approved',
        className: 'bg-emerald-600 text-white',
      }
    case 'REJECTED':
      return {
        label: 'Rejected',
        className: 'bg-slate-600 text-white',
      }
    case 'NEEDS_REVISION':
      return {
        label: 'Needs revision',
        className: 'bg-amber-500 text-white',
      }
    case 'PENDING':
    default:
      return {
        label: 'Awaiting review',
        className: 'bg-slate-100 text-slate-700 ring-1 ring-slate-300',
      }
  }
}

export function formatTimeRemaining(expiresAtIso: string): string {
  const diffMs = new Date(expiresAtIso).getTime() - Date.now()
  if (diffMs <= 0) return 'Expired'
  const minutes = Math.ceil(diffMs / 60000)
  if (minutes >= 60) {
    const h = Math.floor(minutes / 60)
    const m = minutes % 60
    return `${h}h ${m}m left`
  }
  return `${minutes}m left`
}

export function formatTimestamp(iso: string): string {
  try {
    return new Date(iso).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    })
  } catch {
    return iso
  }
}

export function formatQuestionsText(questions: Question[]): string {
  if (questions.length === 0) return 'No open questions remaining.'
  return questions
    .map((q) => `${q.rank}. ${q.text}\n   [${q.priority.toUpperCase()} · ${q.impacts.join(', ')}]`)
    .join('\n\n')
}

export function formatQuestionsEmail(questions: Question[], projectTypeLabel: string): string {
  const header = [
    'Hi,',
    '',
    `Thanks for sharing the details for your ${projectTypeLabel.toLowerCase()} project! Before I send a fixed quote and schedule, could you quickly clarify the following points?`,
    '',
  ]
  const body = questions.map((q) => `${q.rank}. ${q.text}`)
  const footer = [
    '',
    'Once you reply, I will lock in the confirmed scope, timeline, and estimate.',
    '',
    'Best,',
  ]
  return [...header, ...body, ...footer].join('\n')
}

export async function copyToClipboard(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text)
    return true
  } catch {
    try {
      const area = document.createElement('textarea')
      area.value = text
      area.style.position = 'fixed'
      area.style.opacity = '0'
      document.body.appendChild(area)
      area.select()
      const ok = document.execCommand('copy')
      document.body.removeChild(area)
      return ok
    } catch {
      return false
    }
  }
}

export function downloadMarkdownFile(filename: string, content: string): void {
  const blob = new Blob([content], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
}
