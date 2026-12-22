import { ApiStatus } from './ApiStatus'
import { BookOpenIcon, InfoIcon, PlusIcon } from './Icons'

interface AppHeaderProps {
  hasAnalysis: boolean
  onNewBrief: () => void
  onOpenRules: () => void
  onOpenAbout: () => void
}

export function AppHeader({
  hasAnalysis,
  onNewBrief,
  onOpenRules,
  onOpenAbout,
}: AppHeaderProps) {
  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-[#1d1b3f] text-white shadow-sm">
      <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <button
          type="button"
          onClick={onNewBrief}
          className="flex items-center gap-3 text-left transition hover:opacity-90"
        >
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-400/15 ring-1 ring-amber-300/40">
            <img src="/favicon.svg" alt="" className="h-6 w-6" aria-hidden="true" />
          </div>
          <div className="leading-tight">
            <span className="font-display block text-lg font-bold tracking-tight">
              Brief<span className="text-[#f2b949]">Ready</span>
            </span>
            <span className="hidden text-[11px] font-medium tracking-wide text-indigo-200/80 sm:block">
              Clarity before commitment
            </span>
          </div>
        </button>

        <nav className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onOpenRules}
            className="inline-flex items-center gap-1.5 rounded-lg bg-white/8 px-3 py-1.5 text-xs font-medium text-indigo-100 ring-1 ring-white/15 transition hover:bg-white/15"
          >
            <BookOpenIcon className="h-3.5 w-3.5" />
            <span>Checklists &amp; Rules</span>
          </button>

          <button
            type="button"
            onClick={onOpenAbout}
            className="inline-flex items-center gap-1.5 rounded-lg bg-white/8 px-3 py-1.5 text-xs font-medium text-indigo-100 ring-1 ring-white/15 transition hover:bg-white/15"
          >
            <InfoIcon className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">How it works &amp; Limits</span>
            <span className="sm:hidden">Limits</span>
          </button>

          {hasAnalysis && (
            <button
              type="button"
              onClick={onNewBrief}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#f2b949] px-3 py-1.5 text-xs font-semibold text-[#1d1b3f] shadow-sm transition hover:bg-[#e5aa35]"
            >
              <PlusIcon className="h-3.5 w-3.5" />
              <span>New brief</span>
            </button>
          )}

          <ApiStatus />
        </nav>
      </div>
    </header>
  )
}
