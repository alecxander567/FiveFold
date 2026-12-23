// src/components/ui/confirm-context.ts

import { createContext, useContext } from 'react'

export interface ConfirmOptions {
  title: string
  description?: string
  confirmLabel?: string
  cancelLabel?: string
  tone?: 'default' | 'danger'
  /** Show a note field when set. */
  noteLabel?: string
  notePlaceholder?: string
  noteRequired?: boolean
}

export interface ConfirmResult {
  confirmed: boolean
  note: string
}

export interface ConfirmContextValue {
  confirm: (options: ConfirmOptions) => Promise<ConfirmResult>
}

export const ConfirmContext = createContext<ConfirmContextValue | null>(null)

export function useConfirm(): ConfirmContextValue['confirm'] {
  const context = useContext(ConfirmContext)
  if (!context) {
    throw new Error('useConfirm must be used within a ConfirmDialogProvider.')
  }
  return context.confirm
}
