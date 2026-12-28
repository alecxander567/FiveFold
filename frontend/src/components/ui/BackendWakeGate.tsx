// src/components/ui/BackendWakeGate.tsx
// Shows the wake/loading page on first load and whenever the backend sleeps
// while the app is left open. Polls the public health endpoint to wake it.

import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'

import {
  checkBackendHealth,
  getBackendStatus,
  subscribeBackendStatus,
  wakeBackend,
} from '../../lib/backendWake'
import BackendWakeScreen from './BackendWakeScreen'

// Render sleeps the service after 15 minutes of inactivity. Check often enough
// that the wake screen can appear after a long idle period.
const HEARTBEAT_INTERVAL_MS = 5 * 60 * 1000

interface BackendWakeGateProps {
  children: ReactNode
}

function BackendWakeGate({ children }: BackendWakeGateProps) {
  const [awake, setAwake] = useState(getBackendStatus() === 'awake')

  useEffect(() => {
    const unsubscribe = subscribeBackendStatus(() => {
      setAwake(getBackendStatus() === 'awake')
    })

    void wakeBackend()

    const probe = () => {
      void checkBackendHealth().then((alive) => {
        if (!alive) void wakeBackend()
      })
    }

    const heartbeat = window.setInterval(probe, HEARTBEAT_INTERVAL_MS)
    const onVisibilityChange = () => {
      if (document.visibilityState === 'visible') probe()
    }
    document.addEventListener('visibilitychange', onVisibilityChange)

    return () => {
      unsubscribe()
      window.clearInterval(heartbeat)
      document.removeEventListener('visibilitychange', onVisibilityChange)
    }
  }, [])

  return (
    <>
      {!awake && <BackendWakeScreen />}
      <div
        className={awake ? undefined : 'pointer-events-none invisible'}
        aria-hidden={!awake}
      >
        {children}
      </div>
    </>
  )
}

export default BackendWakeGate
