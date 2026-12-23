// src/features/members/InvitationsPanel.tsx

import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import { useConfirm } from '../../components/ui/confirm-context'
import { useLoading } from '../../components/ui/loading-context'
import { membersApi } from './api'
import type { Invitation } from './types'

function formatDate(value: string): string {
  return new Date(value).toLocaleString()
}

function InvitationsPanel() {
  const confirm = useConfirm()
  const { runWithLoading } = useLoading()
  const [invitations, setInvitations] = useState<Invitation[]>([])
  const [total, setTotal] = useState(0)
  const [statusFilter, setStatusFilter] = useState('')
  const [email, setEmail] = useState('')
  const [createdToken, setCreatedToken] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    let active = true
    membersApi
      .listInvitations({ status: statusFilter })
      .then((result) => {
        if (!active) return
        setInvitations(result.results)
        setTotal(result.count)
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load invitations.')
      })
    return () => {
      active = false
    }
  }, [statusFilter, reloadToken])

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    setCreatedToken('')
    try {
      const created = await runWithLoading(
        () => membersApi.createInvitation(email),
        'Creating invitation…',
      )
      setCreatedToken(created.token ?? '')
      setEmail('')
      setReloadToken((token) => token + 1)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create the invitation.')
    } finally {
      setBusy(false)
    }
  }

  async function handleRevoke(invitation: Invitation) {
    const result = await confirm({
      title: 'Revoke this invitation?',
      description: `The pending invitation for ${invitation.email} will no longer be usable.`,
      confirmLabel: 'Revoke invitation',
      tone: 'danger',
    })
    if (!result.confirmed) return
    setBusy(true)
    setError('')
    try {
      await runWithLoading(
        () => membersApi.revokeInvitation(invitation.id),
        'Revoking invitation…',
      )
      setReloadToken((token) => token + 1)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not revoke the invitation.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <form
        onSubmit={handleCreate}
        className="flex flex-wrap items-end gap-2 rounded-2xl border border-border bg-light p-4"
      >
        <label className="text-xs font-bold uppercase tracking-wide">
          Invite an existing account
          <input
            type="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            placeholder="teammate@example.com"
            className="mt-1 block w-72 rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal normal-case tracking-normal"
          />
        </label>
        <button type="submit" disabled={busy} className="btn-primary px-4 py-2 text-xs">
          {busy ? 'Sending…' : 'Create invitation'}
        </button>
        <p className="w-full text-xs text-secondary">
          The account must already exist. The invitation appears in that account's workspace after
          sign-in.
        </p>
      </form>

      {createdToken && (
        <div className="rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-900">
          <p className="font-semibold">Invitation created.</p>
          <p className="mt-1 break-all font-mono text-xs">{createdToken}</p>
          <p className="mt-1 text-xs">
            Shown once. In-app acceptance does not need it; it is reserved for future email links.
          </p>
        </div>
      )}

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <div className="flex items-center gap-2">
        <select
          value={statusFilter}
          onChange={(event) => setStatusFilter(event.target.value)}
          className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
        >
          <option value="">All statuses</option>
          <option value="pending">Pending</option>
          <option value="accepted">Accepted</option>
          <option value="expired">Expired</option>
          <option value="revoked">Revoked</option>
        </select>
        <span className="ml-auto text-xs font-bold text-secondary">{total} invitation(s)</span>
      </div>

      <ul className="space-y-2">
        {invitations.map((invitation) => (
          <li
            key={invitation.id}
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-border bg-light px-4 py-3 text-sm"
          >
            <div>
              <p className="font-semibold">{invitation.email}</p>
              <p className="text-xs text-secondary">
                {invitation.status} · expires {formatDate(invitation.expires_at)} · invited by{' '}
                {invitation.invited_by_email}
              </p>
            </div>
            {invitation.status === 'pending' && (
              <button
                type="button"
                disabled={busy}
                onClick={() => void handleRevoke(invitation)}
                className="rounded-lg border border-red-300 px-3 py-1.5 text-xs font-bold text-red-700 disabled:opacity-50"
              >
                Revoke
              </button>
            )}
          </li>
        ))}
        {invitations.length === 0 && (
          <li className="rounded-xl border border-dashed border-border p-6 text-center text-sm text-secondary">
            No invitations yet.
          </li>
        )}
      </ul>
    </div>
  )
}

export default InvitationsPanel
