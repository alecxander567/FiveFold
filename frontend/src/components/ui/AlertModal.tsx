// src/components/ui/AlertModal.tsx
// Visible modal alert for action errors and success notices.

import { useEffect } from 'react'
import { X } from 'lucide-react'

interface AlertModalProps {
  title?: string
  message: string
  tone?: 'error' | 'success'
  onClose: () => void
}

function AlertModal({ title, message, tone = 'error', onClose }: AlertModalProps) {
  const isError = tone === 'error'

  useEffect(() => {
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        event.stopImmediatePropagation()
        onClose()
      }
    }
    window.addEventListener('keydown', handleKeyDown, true)
    return () => window.removeEventListener('keydown', handleKeyDown, true)
  }, [onClose])

  return (
    <div
      className="modal-backdrop fixed inset-0 z-[130] flex items-center justify-center bg-dark/60 p-4 backdrop-blur-sm"
      role="presentation"
      onClick={onClose}
    >
      <div
        role="alertdialog"
        aria-modal="true"
        aria-live="assertive"
        className="modal-panel flex w-full max-w-sm flex-col items-center gap-4 rounded-2xl border border-border bg-light p-8 text-center shadow-2xl"
        onClick={(event) => event.stopPropagation()}
      >
        {isError ? (
          <span className="submit-status-icon submit-status-error" aria-hidden="true">
            <X size={34} strokeWidth={3} />
          </span>
        ) : (
          <span className="submit-status-icon submit-status-success" aria-hidden="true">
            <svg viewBox="0 0 52 52">
              <circle className="submit-check-circle" cx="26" cy="26" r="23" />
              <path className="submit-check-mark" d="M15 27l7 7 15-16" />
            </svg>
          </span>
        )}
        <div>
          {title && <h2 className="text-2xl font-bold tracking-tight">{title}</h2>}
          <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-secondary">{message}</p>
        </div>
        <button type="button" className="btn-primary w-full" onClick={onClose}>
          Close
        </button>
      </div>
    </div>
  )
}

export default AlertModal
