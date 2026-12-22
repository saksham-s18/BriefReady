import { useState } from 'react'

import { LimitsDialog } from './components/LimitsDialog'
import { Review } from './components/Review'
import { RulesDialog } from './components/RulesDialog'
import { Start } from './components/Start'
import { ToastStack } from './components/Toast'
import { Waiting } from './components/Waiting'
import { useBriefSession } from './hooks/useBriefSession'

export default function App() {
  const session = useBriefSession()
  const [dialog, setDialog] = useState<'rules' | 'limits' | null>(null)
  const { analysis } = session

  function startAgain() {
    // The session id is dropped here, so the review cannot be reopened afterwards.
    if (
      analysis &&
      !window.confirm('Start a new brief? Your current review and edits will be lost.')
    ) {
      return
    }
    session.startNew()
  }

  return (
    <>
      <header className="bar no-print">
        <div className="wrap">
          <button type="button" className="brand" onClick={startAgain}>
            <img src="/favicon.svg" alt="" />
            BriefReady
          </button>
          <nav className="row">
            <button
              type="button"
              className="link"
              onClick={() => {
                setDialog('rules')
                void session.loadRules()
              }}
            >
              How it checks
            </button>
            <button type="button" className="link" onClick={() => setDialog('limits')}>
              Limits and privacy
            </button>
            {analysis && (
              <button type="button" className="btn" onClick={startAgain}>
                New brief
              </button>
            )}
          </nav>
        </div>
      </header>

      <main>
        {session.analyzing ? (
          <Waiting onCancel={session.cancelAnalysis} />
        ) : session.restoring ? (
          <div className="wrap waiting">
            <h2 role="status">Opening your review</h2>
          </div>
        ) : analysis ? (
          <Review key={analysis.analysis_id} analysis={analysis} session={session} />
        ) : (
          <Start
            samples={session.samples}
            initialText={session.lastText}
            error={session.error}
            onAnalyze={(text, type) => void session.analyze(text, type)}
          />
        )}
      </main>

      <footer className="foot no-print">
        <div className="wrap">Made by Team BoringCheese</div>
      </footer>

      <RulesDialog
        open={dialog === 'rules'}
        rules={session.rules}
        loading={session.loadingRules}
        onClose={() => setDialog(null)}
      />
      <LimitsDialog open={dialog === 'limits'} onClose={() => setDialog(null)} />
      <ToastStack notices={session.notices} onDismiss={session.dismissNotice} />
    </>
  )
}
