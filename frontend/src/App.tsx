import { AppHeader } from './components/AppHeader'
import { BriefInputPanel } from './components/BriefInputPanel'
import { ResultsPanel } from './components/ResultsPanel'

export default function App() {
  return (
    <div className="flex min-h-screen flex-col">
      <AppHeader />

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-6 sm:px-6 sm:py-10 lg:px-8">
        <div className="mb-6 max-w-2xl sm:mb-8">
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900 sm:text-3xl">
            Turn a client brief into a scope you can defend.
          </h1>
          <p className="mt-2 text-sm text-slate-600 sm:text-base">
            BriefReady is being built to help freelancers and small teams scope projects from what
            the client actually wrote — every proposed item tied to evidence, every decision
            reviewed by you.
          </p>
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <BriefInputPanel />
          <ResultsPanel />
        </div>
      </main>

      <footer className="border-t border-slate-200 bg-white">
        <p className="mx-auto max-w-7xl px-4 py-4 text-xs text-slate-500 sm:px-6 lg:px-8">
          BriefReady · Milestone 1 foundation build
        </p>
      </footer>
    </div>
  )
}
