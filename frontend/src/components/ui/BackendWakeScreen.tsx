// src/components/ui/BackendWakeScreen.tsx
// Full-screen loading page shown while the backend wakes from sleep.

import logo from '../../assets/fivefold-dark.png'

function BackendWakeScreen() {
  return (
    <div
      className="fixed inset-0 z-[300] flex items-center justify-center bg-cream p-6"
      role="status"
      aria-live="polite"
      aria-busy="true"
      aria-label="Connecting to the server"
    >
      <div className="modal-panel flex w-full max-w-sm flex-col items-center gap-6 rounded-3xl border border-border bg-light px-8 py-10 text-center shadow-2xl">
        <div className="flex flex-col items-center gap-3">
          <span className="flex items-center gap-3" aria-hidden="true">
            <svg viewBox="551 48 358 299" className="w-14">
              <image href={logo} width="1417" height="547" />
            </svg>
            <svg viewBox="305 389 807 83" className="w-36">
              <image href={logo} width="1417" height="547" />
            </svg>
          </span>
          <p className="text-2xl font-extrabold tracking-[-0.04em] text-dark">FiveFold</p>
          <p className="text-[11px] font-bold uppercase tracking-[0.25em] text-secondary">
            Software Development Team
          </p>
        </div>

        <span className="double-spinner" aria-hidden="true" />

        <div>
          <p className="text-sm font-semibold text-dark">Waking up the server…</p>
          <p className="mt-1 text-xs text-secondary">
            The free server sleeps when unused. This can take up to a minute.
          </p>
        </div>
      </div>
    </div>
  )
}

export default BackendWakeScreen
