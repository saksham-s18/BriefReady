import type { Notice } from '../hooks/useBriefSession'

export function ToastStack({
  notices,
  onDismiss,
}: {
  notices: Notice[]
  onDismiss: (id: number) => void
}) {
  return (
    <div className="toasts no-print" aria-live="polite">
      {notices.map((notice) => (
        <div key={notice.id} className={`toast ${notice.tone}`}>
          <p>{notice.message}</p>
          <button type="button" onClick={() => onDismiss(notice.id)}>
            Close
          </button>
        </div>
      ))}
    </div>
  )
}
