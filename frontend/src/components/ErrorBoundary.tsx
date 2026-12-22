import { Component, type ErrorInfo, type ReactNode } from 'react'

interface ErrorBoundaryProps {
  children: ReactNode
}

interface ErrorBoundaryState {
  error: Error | null
}

/** Prevents uncaught React render errors from leaving a blank white screen. */
export class ErrorBoundary extends Component<ErrorBoundaryProps, ErrorBoundaryState> {
  state: ErrorBoundaryState = { error: null }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('BriefReady UI error:', error, info.componentStack)
  }

  handleReset = () => {
    try {
      window.sessionStorage.removeItem('briefready_active_analysis_id')
    } catch {
      // ignore
    }
    this.setState({ error: null })
    window.location.reload()
  }

  render() {
    if (!this.state.error) return this.props.children

    return (
      <div className="flex min-h-screen items-center justify-center bg-[#fbf8f3] p-6">
        <div className="w-full max-w-lg rounded-2xl border border-rose-200 bg-white p-6 shadow-lg">
          <p className="text-xs font-bold tracking-wider text-rose-700 uppercase">
            Display error
          </p>
          <h1 className="mt-1 text-lg font-bold text-[#1d1b3f]">
            Something went wrong while rendering the workspace
          </h1>
          <pre className="mt-3 overflow-x-auto rounded-xl bg-rose-50 p-3 font-mono text-xs text-rose-900">
            {this.state.error.message}
          </pre>
          <div className="mt-4 flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="rounded-xl bg-[#1d1b3f] px-4 py-2 text-xs font-semibold text-white hover:bg-[#2a2757]"
            >
              Reload page
            </button>
            <button
              type="button"
              onClick={this.handleReset}
              className="rounded-xl px-4 py-2 text-xs font-semibold text-slate-700 ring-1 ring-slate-300 hover:bg-slate-100"
            >
              Clear saved session &amp; reload
            </button>
          </div>
        </div>
      </div>
    )
  }
}
