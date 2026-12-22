import { useCallback, useState } from 'react'

import { AboutLimitsModal } from './components/AboutLimitsModal'
import { AnalysisBanner } from './components/AnalysisBanner'
import { AppHeader } from './components/AppHeader'
import { SpinnerIcon } from './components/Icons'
import { IntakeView } from './components/IntakeView'
import { OutputPanel } from './components/OutputPanel'
import { ReviewPanel, type ReviewTab } from './components/ReviewPanel'
import { RulesModal } from './components/RulesModal'
import { SourcePanel } from './components/SourcePanel'
import { ToastStack } from './components/Toast'
import { useBriefSession } from './hooks/useBriefSession'

export default function App() {
  const session = useBriefSession()

  const [reviewTab, setReviewTab] = useState<ReviewTab>('all')
  const [activeItemId, setActiveItemId] = useState<string | null>(null)
  const [activeSpan, setActiveSpan] = useState<{
    sourceId: string
    start: number
    end: number
  } | null>(null)
  const [rulesOpen, setRulesOpen] = useState(false)
  const [aboutOpen, setAboutOpen] = useState(false)

  const handleOpenRules = useCallback(() => {
    setRulesOpen(true)
    void session.loadRules()
  }, [session])

  const handleSelectItemFromSource = useCallback((itemId: string) => {
    setActiveItemId(itemId)
    setActiveSpan(null)
    setReviewTab('all')
    window.requestAnimationFrame(() => {
      document.getElementById(`item-${itemId}`)?.scrollIntoView({
        behavior: 'smooth',
        block: 'center',
      })
    })
  }, [])

  const handleJumpToItem = useCallback((itemId: string) => {
    setActiveItemId(itemId)
    setReviewTab('all')
    window.requestAnimationFrame(() => {
      document.getElementById(`item-${itemId}`)?.scrollIntoView({
        behavior: 'smooth',
        block: 'center',
      })
    })
  }, [])

  const handleJumpToSpan = useCallback((sourceId: string, start: number, end: number) => {
    setActiveSpan({ sourceId, start, end })
  }, [])

  const handleNewBrief = useCallback(() => {
    setActiveItemId(null)
    setActiveSpan(null)
    setReviewTab('all')
    session.startNew()
  }, [session])

  return (
    <div className="flex min-h-screen flex-col bg-[#fbf8f3] text-slate-900">
      <AppHeader
        hasAnalysis={Boolean(session.analysis)}
        onNewBrief={handleNewBrief}
        onOpenRules={handleOpenRules}
        onOpenAbout={() => setAboutOpen(true)}
      />

      <main className="flex-1">
        {session.restoring ? (
          <div className="flex items-center justify-center gap-2 py-24 text-sm text-slate-500">
            <SpinnerIcon className="h-5 w-5 text-[#1d1b3f]" />
            <span>Restoring active session…</span>
          </div>
        ) : !session.analysis ? (
          <IntakeView
            samples={session.samples}
            loadingSamples={session.loadingSamples}
            analyzing={session.analyzing}
            error={session.error}
            onClearError={session.clearError}
            onReloadSamples={session.reloadSamples}
            onAnalyze={session.analyze}
            onCancel={session.cancelAnalysis}
            onOpenRules={handleOpenRules}
          />
        ) : (
          <div className="mx-auto max-w-[1600px] space-y-4 px-4 py-5 sm:px-6">
            <AnalysisBanner
              analysis={session.analysis}
              onRefresh={session.refreshAnalysis}
              onDelete={session.removeSession}
              onJumpToSource={handleJumpToSpan}
            />

            {/* 3-column workspace matching PDF page 8 */}
            <div className="grid items-start gap-4 lg:grid-cols-[minmax(280px,1fr)_minmax(380px,1.45fr)_minmax(300px,1.05fr)]">
              <SourcePanel
                analysis={session.analysis}
                activeItemId={activeItemId}
                activeSpan={activeSpan}
                onSelectItem={handleSelectItemFromSource}
                onHoverItem={setActiveItemId}
              />

              <ReviewPanel
                analysis={session.analysis}
                tab={reviewTab}
                onTabChange={setReviewTab}
                activeItemId={activeItemId}
                busyItemId={session.busyItemId}
                busyAnswerKey={session.busyAnswerKey}
                bulkApproving={session.bulkApproving}
                onSelectItem={setActiveItemId}
                onHoverItem={setActiveItemId}
                onJumpToSpan={handleJumpToSpan}
                onReview={session.review}
                onApproveAllConfirmed={session.approveAllConfirmed}
                onEdit={session.edit}
                onAnswer={session.answer}
              />

              <OutputPanel
                analysis={session.analysis}
                brief={session.brief}
                busyAnswerKey={session.busyAnswerKey}
                onJumpToItem={handleJumpToItem}
                onAnswer={session.answer}
                onNotify={session.pushNotice}
              />
            </div>
          </div>
        )}
      </main>

      <footer className="no-print border-t border-slate-200/80 bg-white/80">
        <div className="mx-auto flex max-w-[1600px] flex-wrap items-center justify-between gap-2 px-4 py-3 text-xs text-slate-500 sm:px-6">
          <span>
            <strong className="font-semibold text-[#1d1b3f]">BriefReady</strong> · Clarity before
            commitment · Team BoringCheese
          </span>
          <span>
            LLM proposes · Backend validates · Human reviews · In-memory session (no database)
          </span>
        </div>
      </footer>

      <RulesModal
        open={rulesOpen}
        rules={session.rules}
        loading={session.loadingRules}
        onClose={() => setRulesOpen(false)}
      />

      <AboutLimitsModal open={aboutOpen} onClose={() => setAboutOpen(false)} />

      <ToastStack notices={session.notices} onDismiss={session.dismissNotice} />
    </div>
  )
}
