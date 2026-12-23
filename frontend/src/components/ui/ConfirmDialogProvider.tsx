// src/components/ui/ConfirmDialogProvider.tsx
// Global confirmation dialog: call `useConfirm()` from anywhere inside the app.

import { useCallback, useRef, useState } from 'react'
import type { ReactNode } from 'react'

import Modal from './Modal'
import { ConfirmContext } from './confirm-context'
import type { ConfirmOptions, ConfirmResult } from './confirm-context'

interface ConfirmDialogProviderProps {
  children: ReactNode
}

function ConfirmDialogProvider({ children }: ConfirmDialogProviderProps) {
  const [options, setOptions] = useState<ConfirmOptions | null>(null)
  const [note, setNote] = useState('')
  const resolverRef = useRef<((result: ConfirmResult) => void) | null>(null)

  const confirm = useCallback((nextOptions: ConfirmOptions) => {
    setOptions(nextOptions)
    setNote('')
    return new Promise<ConfirmResult>((resolve) => {
      resolverRef.current = resolve
    })
  }, [])

  function settle(result: ConfirmResult) {
    resolverRef.current?.(result)
    resolverRef.current = null
    setOptions(null)
    setNote('')
  }

  const noteRequired = Boolean(options?.noteRequired)
  const canConfirm = !noteRequired || note.trim().length > 0
  const isDanger = options?.tone === 'danger'

  return (
    <ConfirmContext.Provider value={{ confirm }}>
      {children}

      {options && (
        <Modal
          title={options.title}
          onClose={() => settle({ confirmed: false, note: '' })}
          size="sm"
        >
          {options.description && (
            <p className="text-sm text-secondary">{options.description}</p>
          )}

          {options.noteLabel && (
            <label className="mt-4 block text-sm font-semibold">
              {options.noteLabel}
              <textarea
                rows={3}
                value={note}
                onChange={(event) => setNote(event.target.value)}
                placeholder={options.notePlaceholder ?? ''}
                className="mt-1 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal outline-none focus:border-gold"
              />
            </label>
          )}

          <div className="mt-5 flex justify-end gap-2">
            <button
              type="button"
              onClick={() => settle({ confirmed: false, note: '' })}
              className="btn-secondary px-4 py-2 text-xs"
            >
              {options.cancelLabel ?? 'Cancel'}
            </button>
            <button
              type="button"
              disabled={!canConfirm}
              onClick={() => settle({ confirmed: true, note: note.trim() })}
              className={`rounded-xl px-4 py-2 text-xs font-bold text-white transition-colors disabled:opacity-50 ${
                isDanger ? 'bg-red-700 hover:bg-red-800' : 'bg-dark hover:bg-gold'
              }`}
            >
              {options.confirmLabel ?? 'Confirm'}
            </button>
          </div>
        </Modal>
      )}
    </ConfirmContext.Provider>
  )
}

export default ConfirmDialogProvider
