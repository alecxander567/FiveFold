// src/features/clients/ClientDetail.tsx

import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { useConfirm } from '../../components/ui/confirm-context'
import { useLoading } from '../../components/ui/loading-context'
import { serviceTypeLabels } from './labels'
import { clientsApi } from './api'
import type {
  ClientActivity,
  ClientContact,
  ClientDetail as ClientDetailData,
  ClientNote,
  ClientStatus,
} from './types'

interface ClientDetailProps {
  client: ClientDetailData
  canManage: boolean
  onChanged: () => void
  onArchived: () => void
}

const statuses: ClientStatus[] = ['prospect', 'active', 'inactive', 'archived']

function formatDate(value: string): string {
  return new Date(value).toLocaleString()
}

function ClientDetail({ client, canManage, onChanged, onArchived }: ClientDetailProps) {
  const confirm = useConfirm()
  const { runWithLoading } = useLoading()
  const [contacts, setContacts] = useState<ClientContact[]>([])
  const [notes, setNotes] = useState<ClientNote[]>([])
  const [activity, setActivity] = useState<ClientActivity[]>([])
  const [status, setStatus] = useState<ClientStatus>(client.status)
  const [contactForm, setContactForm] = useState({
    name: '',
    email: '',
    phone: '',
    is_primary: false,
  })
  const [noteBody, setNoteBody] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    let active = true
    Promise.all([
      clientsApi.listContacts(client.id),
      clientsApi.listActivity(client.id),
      canManage ? clientsApi.listNotes(client.id) : Promise.resolve([]),
    ])
      .then(([contactRows, activityPage, noteRows]) => {
        if (!active) return
        setContacts(contactRows)
        setActivity(activityPage.results)
        setNotes(noteRows)
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load client details.')
      })
    return () => {
      active = false
    }
  }, [client.id, canManage, reloadToken])

  function reload() {
    setReloadToken((token) => token + 1)
  }

  async function run(action: () => Promise<unknown>, message = 'Working…') {
    setBusy(true)
    setError('')
    try {
      await runWithLoading(action, message)
      reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The action failed.')
    } finally {
      setBusy(false)
    }
  }

  async function handleStatusChange(nextStatus: ClientStatus) {
    setStatus(nextStatus)
    await run(() => clientsApi.update(client.id, { status: nextStatus }), 'Updating status…')
    onChanged()
  }

  async function handleArchive() {
    const result = await confirm({
      title: 'Archive this client?',
      description:
        'The client record, contacts, notes, and activity history are kept. You can reactivate it from the status menu later.',
      confirmLabel: 'Archive client',
      tone: 'danger',
    })
    if (!result.confirmed) return
    setBusy(true)
    setError('')
    try {
      await runWithLoading(() => clientsApi.archive(client.id), 'Archiving client…')
      onArchived()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not archive client.')
    } finally {
      setBusy(false)
    }
  }

  async function handleRemoveContact(contact: ClientContact) {
    const result = await confirm({
      title: 'Remove this contact?',
      description: `${contact.name} will be removed from this client.`,
      confirmLabel: 'Remove contact',
      tone: 'danger',
    })
    if (!result.confirmed) return
    await run(() => clientsApi.deleteContact(client.id, contact.id), 'Removing contact…')
    onChanged()
  }

  async function handleDeleteNote(note: ClientNote) {
    const result = await confirm({
      title: 'Delete this note?',
      description: 'This internal note will be permanently deleted.',
      confirmLabel: 'Delete note',
      tone: 'danger',
    })
    if (!result.confirmed) return
    await run(() => clientsApi.deleteNote(client.id, note.id), 'Deleting note…')
  }

  async function handleAddContact(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await run(async () => {
      await clientsApi.createContact(client.id, contactForm)
      setContactForm({ name: '', email: '', phone: '', is_primary: false })
    }, 'Adding contact…')
    // Refresh the parent list so the contact count and activity stay in sync.
    onChanged()
  }

  async function handleAddNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    await run(async () => {
      await clientsApi.createNote(client.id, noteBody)
      setNoteBody('')
    }, 'Adding note…')
  }

  return (
    <div className="space-y-6">
      <header className="rounded-2xl border border-border bg-light p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="section-label">
              {client.client_type} · {serviceTypeLabels[client.service_type]}
            </p>
            <h2 className="text-3xl font-bold tracking-tight">
              {client.organization_name || client.name}
            </h2>
            <p className="mt-1 text-sm text-secondary">
              {client.primary_email || 'No email'} · {client.primary_phone || 'No phone'}
            </p>
            <p className="mt-1 text-xs text-secondary">
              Created {formatDate(client.created_at)}
              {client.created_by_email ? ` by ${client.created_by_email}` : ''}
            </p>
          </div>

          <div className="flex flex-col items-end gap-2">
            <span className="rounded-full bg-dark px-3 py-1 text-xs font-bold uppercase tracking-wide text-cream">
              {client.status}
            </span>
            {canManage && (
              <div className="flex items-center gap-2">
                <select
                  value={status}
                  disabled={busy}
                  onChange={(event) => void handleStatusChange(event.target.value as ClientStatus)}
                  className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
                >
                  {statuses.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  disabled={busy || client.status === 'archived'}
                  onClick={() => void handleArchive()}
                  className="rounded-lg border border-red-300 px-3 py-2 text-sm font-semibold text-red-700 disabled:opacity-50"
                >
                  Archive
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <section className="rounded-2xl border border-border bg-light p-6">
        <h3 className="text-lg font-bold">Contacts</h3>
        <ul className="mt-3 space-y-2">
          {contacts.length === 0 && <li className="text-sm text-secondary">No contacts yet.</li>}
          {contacts.map((contact) => (
            <li
              key={contact.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border bg-white px-3 py-2 text-sm"
            >
              <span>
                <strong>{contact.name}</strong>
                {contact.is_primary ? ' · primary' : ''}
                {contact.email ? ` · ${contact.email}` : ''}
                {contact.phone ? ` · ${contact.phone}` : ''}
              </span>
              {canManage && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void handleRemoveContact(contact)}
                  className="text-xs font-bold text-red-700 disabled:opacity-50"
                >
                  Remove
                </button>
              )}
            </li>
          ))}
        </ul>

        {canManage && (
          <form onSubmit={handleAddContact} className="mt-4 grid gap-2 sm:grid-cols-4">
            <input
              required
              placeholder="Name"
              value={contactForm.name}
              onChange={(event) => setContactForm({ ...contactForm, name: event.target.value })}
              className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
            />
            <input
              placeholder="Email"
              value={contactForm.email}
              onChange={(event) => setContactForm({ ...contactForm, email: event.target.value })}
              className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
            />
            <input
              placeholder="Phone"
              value={contactForm.phone}
              onChange={(event) => setContactForm({ ...contactForm, phone: event.target.value })}
              className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
            />
            <div className="flex items-center gap-2">
              <label className="flex items-center gap-1 text-xs font-semibold">
                <input
                  type="checkbox"
                  checked={contactForm.is_primary}
                  onChange={(event) =>
                    setContactForm({ ...contactForm, is_primary: event.target.checked })
                  }
                />
                Primary
              </label>
              <button type="submit" disabled={busy} className="btn-primary px-3 py-2 text-xs">
                Add
              </button>
            </div>
          </form>
        )}
      </section>

      {canManage && (
        <section className="rounded-2xl border border-border bg-light p-6">
          <h3 className="text-lg font-bold">Internal notes</h3>
          <p className="text-xs text-secondary">
            Private: visible to Administrators and Co-Administrators only.
          </p>
          <ul className="mt-3 space-y-2">
            {notes.length === 0 && <li className="text-sm text-secondary">No notes yet.</li>}
            {notes.map((note) => (
              <li key={note.id} className="rounded-lg border border-border bg-white px-3 py-2 text-sm">
                <div className="flex items-start justify-between gap-3">
                  <p className="whitespace-pre-wrap">{note.body}</p>
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleDeleteNote(note)}
                    className="shrink-0 text-xs font-bold text-red-700 disabled:opacity-50"
                  >
                    Delete
                  </button>
                </div>
                <p className="mt-1 text-xs text-secondary">
                  {note.author_email ?? 'Unknown'} · {formatDate(note.created_at)}
                </p>
              </li>
            ))}
          </ul>

          <form onSubmit={handleAddNote} className="mt-3 flex gap-2">
            <textarea
              required
              rows={2}
              placeholder="Add a private note…"
              value={noteBody}
              onChange={(event) => setNoteBody(event.target.value)}
              className="flex-1 rounded-lg border border-border bg-white px-3 py-2 text-sm"
            />
            <button type="submit" disabled={busy} className="btn-primary self-end px-4 py-2 text-xs">
              Add note
            </button>
          </form>
        </section>
      )}

      <section className="rounded-2xl border border-border bg-light p-6">
        <h3 className="text-lg font-bold">Activity</h3>
        <ol className="mt-3 space-y-3">
          {activity.length === 0 && <li className="text-sm text-secondary">No activity yet.</li>}
          {activity.map((event) => (
            <li key={event.id} className="border-l-2 border-sand pl-3 text-sm">
              <p className="font-semibold">{event.summary || event.action}</p>
              <p className="text-xs text-secondary">
                {event.action} · {event.actor_email ?? 'system'} · {formatDate(event.created_at)}
              </p>
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}

export default ClientDetail
