import { useEffect, useRef } from 'react'

const FOCUSABLE = 'button:not(:disabled), a[href], input, textarea, select'

/** Keyboard behaviour for a modal: focus moves in, stays in, and returns on close; Escape closes. */
export function useDialog(open: boolean, onClose: () => void) {
  const ref = useRef<HTMLDivElement>(null)
  const closeRef = useRef(onClose)

  useEffect(() => {
    closeRef.current = onClose
  }, [onClose])

  useEffect(() => {
    if (!open) return
    const opener = document.activeElement
    ref.current?.focus()

    function onKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        closeRef.current()
        return
      }
      if (event.key !== 'Tab' || !ref.current) return
      const targets = ref.current.querySelectorAll<HTMLElement>(FOCUSABLE)
      const first = targets[0]
      const last = targets[targets.length - 1]
      const current = document.activeElement
      if (event.shiftKey && (current === first || current === ref.current)) {
        event.preventDefault()
        last?.focus()
      } else if (!event.shiftKey && current === last) {
        event.preventDefault()
        first?.focus()
      }
    }

    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('keydown', onKeyDown)
      if (opener instanceof HTMLElement) opener.focus()
    }
  }, [open])

  return ref
}
