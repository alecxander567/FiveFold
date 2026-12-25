// src/components/ui/alert-context.ts

import { createContext, useContext } from 'react'

export type AlertTone = 'error' | 'success'

export interface AlertOptions {
  title?: string
  message: string
  tone?: AlertTone
}

export interface AlertContextValue {
  /** Shows the global alert modal. Call it from anywhere inside the app. */
  showAlert: (options: AlertOptions) => void
}

export const AlertContext = createContext<AlertContextValue | null>(null)

export function useAlert(): AlertContextValue {
  const context = useContext(AlertContext)
  if (!context) {
    throw new Error('useAlert must be used within an AlertDialogProvider.')
  }
  return context
}
