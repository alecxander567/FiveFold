// src/features/notifications/NotificationsPanel.tsx

import { useEffect, useState } from 'react'

import { notificationsApi } from '../requests/api'
import type { NotificationItem, NotificationPreference } from '../requests/types'

interface NotificationsPanelProps {
  onReadStateChange?: () => void
  onReady?: () => void
}

const eventLabels: Record<string, string> = {
  'task.assigned': 'Task assigned',
  'task.reassigned': 'Task reassigned',
  'task.completion_approved': 'Completion approved',
  'task.completion_declined': 'Completion declined',
  'task.due_soon': 'Due soon reminder',
  'task.overdue': 'Overdue notice',
  'project.member_added': 'Added to project',
  'project.member_updated': 'Project membership updated',
  'project.member_removed': 'Project membership changed',
  'project.status_changed': 'Project status changed',
  'project.schedule_changed': 'Project schedule changed',
  'project.milestone_changed': 'Project milestone changed',
  'calendar.created': 'Event created',
  'calendar.rescheduled': 'Event rescheduled',
  'calendar.cancelled': 'Event cancelled',
}

function NotificationsPanel({ onReadStateChange, onReady }: NotificationsPanelProps) {
  const [items, setItems] = useState<NotificationItem[]>([])
  const [total, setTotal] = useState(0)
  const [unreadOnly, setUnreadOnly] = useState(false)
  const [error, setError] = useState('')
  const [reloadToken, setReloadToken] = useState(0)
  const [busyId, setBusyId] = useState<string | null>(null)

  const [preferences, setPreferences] = useState<NotificationPreference[]>([])
  const [prefsError, setPrefsError] = useState('')
  const [prefsBusy, setPrefsBusy] = useState<string | null>(null)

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
      .finally(() => {
        if (active) onReady?.()
      })
    return () => {
      active = false
    }
  }, [unreadOnly, reloadToken, onReady])

  useEffect(() => {
    let active = true
    notificationsApi
      .listPreferences()
      .then((result) => {
        if (!active) return
        setPreferences(result)
        setPrefsError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setPrefsError(err instanceof Error ? err.message : 'Could not load preferences.')
      })
    return () => {
      active = false
    }
  }, [])

  async function markRead(id: string) {
    setBusyId(id)
    try {
      await notificationsApi.markRead(id)
      setReloadToken((token) => token + 1)
      onReadStateChange?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not mark the notification as read.')
    } finally {
      setBusyId(null)
    }
  }

  async function markAllRead() {
    try {
      await notificationsApi.markAllRead()
      setReloadToken((token) => token + 1)
      onReadStateChange?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not mark all notifications as read.')
    }
  }

  async function togglePreference(
    eventType: string,
    field: 'in_app_enabled' | 'email_enabled',
    value: boolean,
  ) {
    setPrefsBusy(`${eventType}:${field}`)
    setPrefsError('')
    try {
      const updated = await notificationsApi.updatePreference(eventType, { [field]: value })
      setPreferences((current) =>
        current.map((pref) =>
          pref.event_type === eventType
            ? {
                ...pref,
                in_app_enabled: updated.in_app_enabled,
                email_enabled: updated.email_enabled,
              }
            : pref,
        ),
      )
    } catch (err) {
      setPrefsError(err instanceof Error ? err.message : 'Could not update the preference.')
    } finally {
      setPrefsBusy(null)
    }
  }

  return (
    <div className="space-y-6">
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
          <button
            type="button"
            onClick={() => void markAllRead()}
            className="ml-auto rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold"
          >
            Mark all as read
          </button>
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
                    {eventLabels[item.event_type] ?? item.event_type} ·{' '}
                    {new Date(item.created_at).toLocaleString()}
                  </p>
                </div>
                {!item.read_at && (
                  <button
                    type="button"
                    disabled={busyId === item.id}
                    onClick={() => void markRead(item.id)}
                    className="rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold disabled:opacity-60"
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

      <section className="space-y-3 rounded-2xl border border-border bg-light p-4">
        <div>
          <h3 className="text-lg font-bold">Notification preferences</h3>
          <p className="text-sm text-secondary">
            In-app updates stay available. Choose which types also send email. Client request alerts are
            always sent to all active members.
          </p>
        </div>
        {prefsError && (
          <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{prefsError}</p>
        )}
        <div className="overflow-x-auto">
          <table className="w-full min-w-[420px] text-left text-sm">
            <thead className="border-b border-border text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
              <tr>
                <th className="px-2 py-2">Event</th>
                <th className="px-2 py-2 text-center">In-app</th>
                <th className="px-2 py-2 text-center">Email</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {preferences.map((pref) => (
                <tr key={pref.event_type}>
                  <td className="px-2 py-2 font-semibold">
                    {eventLabels[pref.event_type] ?? pref.event_type}
                  </td>
                  <td className="px-2 py-2 text-center">
                    <input
                      type="checkbox"
                      checked={pref.in_app_enabled}
                      disabled
                      onChange={(event) =>
                        void togglePreference(
                          pref.event_type,
                          'in_app_enabled',
                          event.target.checked,
                        )
                      }
                      aria-label={`${eventLabels[pref.event_type] ?? pref.event_type} in-app`}
                      className="h-4 w-4 accent-[#a17d56]"
                    />
                  </td>
                  <td className="px-2 py-2 text-center">
                    <input
                      type="checkbox"
                      checked={pref.email_enabled}
                      disabled={prefsBusy !== null}
                      onChange={(event) =>
                        void togglePreference(
                          pref.event_type,
                          'email_enabled',
                          event.target.checked,
                        )
                      }
                      aria-label={`${eventLabels[pref.event_type] ?? pref.event_type} email`}
                      className="h-4 w-4 accent-[#a17d56]"
                    />
                  </td>
                </tr>
              ))}
              {preferences.length === 0 && (
                <tr>
                  <td colSpan={3} className="px-2 py-4 text-center text-sm text-secondary">
                    No preferences available.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}

export default NotificationsPanel
