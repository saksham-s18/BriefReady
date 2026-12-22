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
      <main className="wrap waiting">
        <div>
          <h2>This page stopped working</h2>
          <p>Reload to carry on. If it happens again, start over.</p>
          <div className="row" style={{ justifyContent: 'center' }}>
            <button type="button" className="btn btn-main" onClick={() => window.location.reload()}>
              Reload
            </button>
            <button type="button" className="btn" onClick={this.handleReset}>
              Start over
            </button>
          </div>
        </div>
      </main>
    )
  }
}
