// src/components/ui/LoadingDialogProvider.tsx
// Global modal loading state: call `useLoading().runWithLoading()` anywhere.

import { useCallback, useState } from 'react'
import type { ReactNode } from 'react'

import LoadingOverlay from './LoadingOverlay'
import { LoadingContext } from './loading-context'

interface LoadingDialogProviderProps {
  children: ReactNode
}

function LoadingDialogProvider({ children }: LoadingDialogProviderProps) {
  const [pending, setPending] = useState(0)
  const [message, setMessage] = useState('Loading…')

  const runWithLoading = useCallback(
    async <T,>(task: () => Promise<T>, nextMessage = 'Loading…'): Promise<T> => {
      setPending((count) => count + 1)
      setMessage(nextMessage)
      try {
        return await task()
      } finally {
        setPending((count) => Math.max(0, count - 1))
      }
    },
    [],
  )

  return (
    <LoadingContext.Provider value={{ runWithLoading }}>
      {children}
      {pending > 0 && <LoadingOverlay message={message} />}
    </LoadingContext.Provider>
  )
}

export default LoadingDialogProvider
