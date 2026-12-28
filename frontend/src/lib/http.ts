// src/lib/http.ts
// Shared JSON fetch helper for the API integration. Handles session cookies,
// CSRF headers, backend wake-up retries, and consistent API error messages.

import { isBackendUnavailableStatus, wakeBackend } from './backendWake'

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? '/api/v1'

export class ApiError extends Error {
  status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function readCookie(name: string): string | null {
  const prefix = `${name}=`
  const row = document.cookie.split('; ').find((entry) => entry.startsWith(prefix))
  return row ? decodeURIComponent(row.slice(prefix.length)) : null
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method ?? 'GET').toUpperCase()
  const headers = new Headers(options.headers)

  if (options.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (!['GET', 'HEAD', 'OPTIONS', 'TRACE'].includes(method)) {
    const csrfToken = readCookie('csrftoken')
    if (csrfToken) headers.set('X-CSRFToken', csrfToken)
  }

  const send = () =>
    fetch(`${API_BASE_URL}${path}`, {
      ...options,
      method,
      headers,
      credentials: 'include',
      cache: 'no-store',
    })

  let response: Response
  try {
    response = await send()
  } catch (error) {
    // Network error: likely the sleeping backend. Wake it, then retry once.
    await wakeBackend()
    try {
      response = await send()
    } catch {
      throw error
    }
  }

  if (isBackendUnavailableStatus(response.status)) {
    // The proxy answered while the backend was asleep. Wake it, then retry once.
    await wakeBackend()
    response = await send()
  }

  if (response.status === 204) return undefined as T

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(response.status, extractErrorMessage(data, response.status))
  }
  return data as T
}

function extractErrorMessage(data: unknown, status: number): string {
  if (data && typeof data === 'object') {
    if ('detail' in data && typeof data.detail === 'string') return data.detail
    const entries = Object.entries(data as Record<string, unknown>)
    if (entries.length > 0) {
      const [field, value] = entries[0]
      const text = Array.isArray(value) ? value.join(' ') : String(value)
      return `${field}: ${text}`
    }
  }
  return `Request failed with status ${status}.`
}

export function toQuery(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams()
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== '') search.set(key, String(value))
  })
  const query = search.toString()
  return query ? `?${query}` : ''
}
