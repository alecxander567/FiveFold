// src/components/ui/LoadingOverlay.tsx
// Non-dismissible modal loading state with a double-ring spinner.

interface LoadingOverlayProps {
  message: string
}

function LoadingOverlay({ message }: LoadingOverlayProps) {
  return (
    <div
      className="modal-backdrop fixed inset-0 z-[110] flex items-center justify-center bg-dark/60 p-4 backdrop-blur-sm"
      role="alertdialog"
      aria-modal="true"
      aria-busy="true"
      aria-label={message}
    >
      <div className="modal-panel flex w-full max-w-xs flex-col items-center gap-5 rounded-2xl border border-border bg-light p-8 shadow-2xl">
        <span className="double-spinner" aria-hidden="true" />
        <p className="text-sm font-semibold text-dark">{message}</p>
      </div>
    </div>
  )
}

export default LoadingOverlay
