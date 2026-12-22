import { useEffect, useState } from 'react'

export function Waiting({ onCancel }: { onCancel: () => void }) {
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    const timer = window.setTimeout(() => setSlow(true), 9000)
    return () => window.clearTimeout(timer)
  }, [])

  return (
    <div className="wrap waiting">
      <div>
        <div className="copies" aria-hidden="true">
          <i />
          <i />
          <i />
        </div>
        <h2 role="status">
          {slow ? 'Still reading. The AI model is busy.' : 'Reading the message'}
        </h2>
        <p>
          {slow ? 'You’ll have a result within 30 seconds.' : 'This usually takes about 5 seconds.'}
        </p>
        <button type="button" className="btn" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </div>
  )
}
