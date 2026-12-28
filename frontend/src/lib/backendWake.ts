// src/lib/backendWake.ts
// Keeps track of whether the backend is awake. Render's free tier sleeps the
// backend after a period of inactivity, so the UI shows a wake screen and
// polls the public health endpoint until the server answers again.

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? '/api/v1') as string

const HEALTH_TIMEOUT_MS = 12000
const RETRY_DELAY_MS = 2500

export function getHealthUrl(): string {
  if (/^https?:\/\//i.test(API_BASE_URL)) {
    const origin = new URL(API_BASE_URL).origin
    return `${origin}/health/`
  }
  return '/health/'
}

export async function checkBackendHealth(): Promise<boolean> {
  const controller = new AbortController()
  const timeoutId = window.setTimeout(() => controller.abort(), HEALTH_TIMEOUT_MS)
  try {
    const separator = getHealthUrl().includes('?') ? '&' : '?'
    const response = await fetch(`${getHealthUrl()}${separator}wake=${Date.now()}`, {
      method: 'GET',
      cache: 'no-store',
      credentials: 'omit',
      signal: controller.signal,
    })
    return response.ok
  } catch {
    // Network failure or timeout: the backend is asleep or starting up.
    return false
  } finally {
    window.clearTimeout(timeoutId)
  }
}

export type BackendStatus = 'awake' | 'waking'

let status: BackendStatus = 'waking'
let wakePromise: Promise<void> | null = null
const listeners = new Set<() => void>()

function setStatus(next: BackendStatus) {
  if (status === next) return
  status = next
  listeners.forEach((listener) => listener())
}

export function getBackendStatus(): BackendStatus {
  return status
}

export function subscribeBackendStatus(listener: () => void): () => void {
  listeners.add(listener)
  return () => {
    listeners.delete(listener)
  }
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => window.setTimeout(resolve, ms))
}

/**
 * Show the wake screen and poll until the backend health check succeeds.
 * Concurrent callers share the same wake loop.
 */
export function wakeBackend(): Promise<void> {
  if (wakePromise) return wakePromise
  setStatus('waking')
  wakePromise = (async () => {
    while (true) {
      const alive = await checkBackendHealth()
      if (alive) {
        setStatus('awake')
        return
      }
      await sleep(RETRY_DELAY_MS)
    }
  })().finally(() => {
    wakePromise = null
  })
  return wakePromise
}

export function isBackendUnavailableStatus(statusCode: number): boolean {
  return statusCode === 502 || statusCode === 503 || statusCode === 504
}
