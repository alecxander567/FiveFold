// src/components/ui/SubmitStatusModal.tsx
// Success and error modal shown after a public form submission finishes.

import { useEffect } from 'react'
import { X } from 'lucide-react'

interface SubmitStatusModalProps {
  status: 'success' | 'error'
  message: string
  onClose: () => void
}

function SubmitStatusModal({ status, message, onClose }: SubmitStatusModalProps) {
  const success = status === 'success'

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  return (
    <div
      className="modal-backdrop fixed inset-0 z-[110] flex items-center justify-center bg-dark/60 p-4 backdrop-blur-sm"
      role="presentation"
      onClick={onClose}
    >
      <div
        role={success ? 'dialog' : 'alertdialog'}
        aria-modal="true"
        aria-live="polite"
        className="modal-panel flex w-full max-w-sm flex-col items-center gap-4 rounded-2xl border border-border bg-light p-8 text-center shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        {success ? (
          <span className="submit-status-icon submit-status-success" aria-hidden="true">
            <svg viewBox="0 0 52 52">
              <circle className="submit-check-circle" cx="26" cy="26" r="23" />
              <path className="submit-check-mark" d="M15 27l7 7 15-16" />
            </svg>
          </span>
        ) : (
          <span className="submit-status-icon submit-status-error" aria-hidden="true">
            <X size={34} strokeWidth={3} />
          </span>
        )}
        <h2 className="text-2xl font-bold tracking-tight">
          {success ? 'Submitted' : 'Submission Failed'}
        </h2>
        <p className="text-sm leading-relaxed text-secondary">{message}</p>
        <button type="button" className="btn-primary w-full" onClick={onClose}>
          {success ? 'Close' : 'Try Again'}
        </button>
      </div>
    </div>
  )
}

export default SubmitStatusModal
