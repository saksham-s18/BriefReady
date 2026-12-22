import type { Notice } from '../hooks/useBriefSession'
import { AlertTriangleIcon, CheckCircleIcon, CloseIcon, InfoIcon, XCircleIcon } from './Icons'

interface ToastStackProps {
  notices: Notice[]
  onDismiss: (id: number) => void
}

const STYLES: Record<Notice['tone'], string> = {
  success: 'border-emerald-200 bg-emerald-50 text-emerald-950',
  error: 'border-rose-200 bg-rose-50 text-rose-950',
  warning: 'border-amber-200 bg-amber-50 text-amber-950',
  info: 'border-indigo-200 bg-indigo-50 text-indigo-950',
}

export function ToastStack({ notices, onDismiss }: ToastStackProps) {
  if (notices.length === 0) return null

  return (
    <div
      className="no-print pointer-events-none fixed right-4 bottom-4 z-50 flex w-full max-w-sm flex-col gap-2"
      aria-live="polite"
    >
      {notices.map((notice) => (
        <div
          key={notice.id}
          role={notice.tone === 'error' ? 'alert' : 'status'}
          className={`pointer-events-auto flex items-start gap-2.5 rounded-xl border px-3.5 py-2.5 text-sm shadow-lg ${STYLES[notice.tone]}`}
        >
          {notice.tone === 'success' && <CheckCircleIcon className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />}
          {notice.tone === 'error' && <XCircleIcon className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />}
          {notice.tone === 'warning' && <AlertTriangleIcon className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />}
          {notice.tone === 'info' && <InfoIcon className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />}
          <p className="flex-1 leading-snug">{notice.message}</p>
          <button
            type="button"
            onClick={() => onDismiss(notice.id)}
            aria-label="Dismiss notification"
            className="rounded p-0.5 opacity-60 transition hover:opacity-100"
          >
            <CloseIcon className="h-3.5 w-3.5" />
          </button>
        </div>
      ))}
    </div>
  )
}
