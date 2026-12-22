import { useApiHealth } from '../hooks/useApiHealth'

const DOT_CLASSES = {
  checking: 'bg-amber-400 animate-pulse',
  online: 'bg-emerald-400',
  offline: 'bg-rose-400',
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
    <div
      className="flex items-center gap-2 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-indigo-100 ring-1 ring-white/15"
      role="status"
      aria-live="polite"
      title={title}
    >
      <span className={`h-2 w-2 rounded-full ${DOT_CLASSES[state.status]}`} aria-hidden="true" />
      <span>{label}</span>
      {state.status === 'offline' && (
        <button
          type="button"
          onClick={retry}
          className="ml-1 rounded bg-white/15 px-1.5 py-0.5 text-[11px] font-semibold text-white hover:bg-white/25"
        >
          Retry
        </button>
      )}
    </div>
  )
}
