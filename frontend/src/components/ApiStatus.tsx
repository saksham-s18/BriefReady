import { useApiHealth } from '../hooks/useApiHealth'

const DOT_CLASSES = {
  checking: 'bg-amber-400 animate-pulse',
  online: 'bg-emerald-500',
  offline: 'bg-rose-500',
} as const

/** Live indicator backed by a real call to the backend `/health` endpoint. */
export function ApiStatus() {
  const { state, retry } = useApiHealth()

  const label =
    state.status === 'checking'
      ? 'Checking API…'
      : state.status === 'online'
        ? `API online · v${state.data.version}`
        : 'API unreachable'

  const title = state.status === 'offline' ? state.error : undefined

  return (
    <div className="flex items-center gap-2 text-sm" role="status" aria-live="polite">
      <span className={`h-2 w-2 rounded-full ${DOT_CLASSES[state.status]}`} aria-hidden="true" />
      <span className="text-slate-600" title={title}>
        {label}
      </span>
      {state.status === 'offline' && (
        <button
          type="button"
          onClick={retry}
          className="rounded-md px-2 py-1 text-xs font-medium text-slate-700 ring-1 ring-slate-300 hover:bg-slate-100 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-600"
        >
          Retry
        </button>
      )}
    </div>
  )
}
