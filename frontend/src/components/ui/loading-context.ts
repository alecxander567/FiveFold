// src/components/ui/loading-context.ts

import { createContext, useContext } from 'react'

export interface LoadingContextValue {
  /**
   * Runs an async operation while the global loading overlay is visible.
   * Supports concurrent operations by reference counting.
   */
  runWithLoading: <T>(task: () => Promise<T>, message?: string) => Promise<T>
}

export const LoadingContext = createContext<LoadingContextValue | null>(null)

export function useLoading(): LoadingContextValue {
  const context = useContext(LoadingContext)
  if (!context) {
    throw new Error('useLoading must be used within a LoadingDialogProvider.')
  }
  return context
}
