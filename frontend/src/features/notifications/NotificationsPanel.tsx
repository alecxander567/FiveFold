// src/features/notifications/NotificationsPanel.tsx

import { useEffect, useState } from 'react'

import { notificationsApi } from '../requests/api'
import type { NotificationItem } from '../requests/types'

function NotificationsPanel() {
  const [items, setItems] = useState<NotificationItem[]>([])
  const [total, setTotal] = useState(0)
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [error, setError] = useState('')
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    let active = true
    notificationsApi
      .list({ unread: unreadOnly })
      .then((result) => {
        if (!active) return
        setItems(result.results)
        setTotal(result.count)
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load notifications.')
      })
    return () => {
      active = false
    }
  }, [unreadOnly, reloadToken])

  async function markRead(id: string) {
    try {
      await notificationsApi.markRead(id)
      setReloadToken((token) => token + 1)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not mark the notification as read.')
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-sm font-semibold">
          <input
            type="checkbox"
            checked={unreadOnly}
            onChange={(event) => setUnreadOnly(event.target.checked)}
            className="h-4 w-4 accent-[#a17d56]"
          />
          Unread only
        </label>
        <span className="text-xs font-bold text-secondary">{total} notification(s)</span>
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <div className="space-y-2">
        {items.map((item) => (
          <article
            key={item.id}
            className={`rounded-2xl border p-4 ${
              item.read_at ? 'border-border bg-light' : 'border-gold/40 bg-white'
            }`}
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="font-semibold">{item.title}</p>
                {item.body && <p className="mt-1 text-sm text-secondary">{item.body}</p>}
                <p className="mt-2 text-xs text-secondary">
                  {new Date(item.created_at).toLocaleString()}
                </p>
              </div>
              {!item.read_at && (
                <button
                  type="button"
                  onClick={() => void markRead(item.id)}
                  className="rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold"
                >
                  Mark as read
                </button>
              )}
            </div>
          </article>
        ))}
        {items.length === 0 && (
          <p className="rounded-2xl border border-border bg-light p-8 text-center text-sm text-secondary">
            No notifications yet.
          </p>
        )}
      </div>
    </div>
  )
}

export default NotificationsPanel
