// src/components/ui/AlertDialogProvider.tsx
// Global alert modal: call `useAlert().showAlert()` anywhere in the app.

import { useCallback, useState } from 'react'
import type { ReactNode } from 'react'

import AlertModal from './AlertModal'
import { AlertContext } from './alert-context'
import type { AlertOptions } from './alert-context'

interface AlertDialogProviderProps {
  children: ReactNode
}

function AlertDialogProvider({ children }: AlertDialogProviderProps) {
  const [alert, setAlert] = useState<AlertOptions | null>(null)

  const showAlert = useCallback((options: AlertOptions) => {
    setAlert(options)
  }, [])

  return (
    <AlertContext.Provider value={{ showAlert }}>
      {children}
      {alert && (
        <AlertModal
          title={alert.title}
          message={alert.message}
          tone={alert.tone ?? 'error'}
          onClose={() => setAlert(null)}
        />
      )}
    </AlertContext.Provider>
  )
}

export default AlertDialogProvider
