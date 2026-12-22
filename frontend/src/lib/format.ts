import type { BriefEntry, Meta, ProjectType, Question } from '../types/api'

export const PROJECT_TYPE_LABELS: Record<ProjectType, string> = {
  website: 'Website',
  branding: 'Branding',
  web_app: 'Web app',
}

/** Says plainly which reader produced the suggestions, so nobody mistakes a replay for AI. */
export function readBy(meta: Meta): string {
  if (meta.proposal_source.startsWith('sample:')) return 'Prepared example, no AI used'
  if (meta.proposal_source === 'offline_rules') return 'Read offline, no AI used'
  const model = (meta.model ?? meta.proposal_source).split('/').pop()
  return meta.proposal_source === 'groq' ? `Read by ${model} on Groq` : `Read by ${model}`
}

const SENT_KEY = 'briefready_sent_questions'

/** The questions as they were numbered in the email, so that a reply can be matched later. */
export function saveSentQuestions(analysisId: string, questions: Question[]): void {
  try {
    window.sessionStorage.setItem(SENT_KEY, JSON.stringify({ analysisId, questions }))
  } catch {
    // Storage can be blocked; the order is then only kept while the step is open.
  }
}

export function loadSentQuestions(analysisId: string): Question[] | null {
  try {
    const saved = JSON.parse(window.sessionStorage.getItem(SENT_KEY) ?? 'null')
    return saved?.analysisId === analysisId ? saved.questions : null
  } catch {
    return null
  }
}

export function forgetSentQuestions(): void {
  try {
    window.sessionStorage.removeItem(SENT_KEY)
  } catch {
    // ignore
  }
}

/** A recorded answer is its own quote, so its title would only repeat it. */
export function entryName(entry: Pick<BriefEntry, 'topic' | 'title' | 'evidence'>): string {
  if (!entry.topic) return entry.title
  const repeats = entry.evidence.some((e) => e.quote.trim() === entry.title)
  return repeats ? entry.topic : `${entry.topic}: ${entry.title}`
}

/** The server sends straight quotes; the page uses typographic ones. */
export function curly(text: string): string {
  return text.replace(/"([^"]*)"/g, '“$1”')
}

export function formatTimeRemaining(expiresAtIso: string): string {
  const diffMs = new Date(expiresAtIso).getTime() - Date.now()
  if (diffMs <= 0) return 'a moment'
  const minutes = Math.ceil(diffMs / 60000)
  if (minutes >= 60) {
    const h = Math.floor(minutes / 60)
    const m = minutes % 60
    return m > 0 ? `${h}h ${m}m` : `${h}h`
  }
  return `${minutes} min`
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

export function formatQuestionsEmail(questions: Question[], projectType: string): string {
  const project = projectType ? `${projectType.toLowerCase()} project` : 'project'
  return [
    'Hi,',
    '',
    `Thanks for the details about your ${project}. Before I quote, could you help me with these questions? Short answers next to the numbers are fine.`,
    '',
    ...questions.map((q, index) => `${index + 1}. ${q.text}`),
    '',
    'Thanks!',
  ].join('\n')
}

/** The brief with the project's name in its heading. The name is the freelancer's own text. */
export function namedBrief(markdown: string, name: string): string {
  const clean = name.trim().replace(/\s+/g, ' ')
  return clean ? markdown.replace(/^# Project brief/, () => `# Project brief: ${clean}`) : markdown
}

export function fileNameFor(name: string): string {
  const slug = name
    .trim()
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, '-')
    .replace(/^-|-$/g, '')
  return `${slug || 'project'}-brief.md`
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
