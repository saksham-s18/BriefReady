import { ApiStatus } from './ApiStatus'

export function AppHeader() {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 sm:px-6 lg:px-8">
        <div className="flex items-center gap-3">
          <img src="/favicon.svg" alt="" className="h-8 w-8" aria-hidden="true" />
          <div className="leading-tight">
            <span className="block text-base font-semibold tracking-tight">BriefReady</span>
            <span className="hidden text-xs text-slate-500 sm:block">
              Evidence-first project scoping
            </span>
          </div>
        </div>
        <ApiStatus />
      </div>
    </header>
  )
}
