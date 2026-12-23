// src/features/members/JoinRequestsPanel.tsx

import { useEffect, useState } from 'react'

import { useConfirm } from '../../components/ui/confirm-context'
import { useLoading } from '../../components/ui/loading-context'
import { membersApi } from './api'
import type { JoinRequest } from './types'
import type { CurrentUser } from '../auth/types'

interface JoinRequestsPanelProps {
  user: CurrentUser
}

const actionClass =
  'rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold disabled:opacity-50'

function formatDate(value: string): string {
  return new Date(value).toLocaleString()
}

function JoinRequestsPanel({ user }: JoinRequestsPanelProps) {
  const confirm = useConfirm()
  const { runWithLoading } = useLoading()
  const canManage = user.role === 'admin' || user.role === 'co_admin'
  const [requests, setRequests] = useState<JoinRequest[]>([])
  const [total, setTotal] = useState(0)
  const [statusFilter, setStatusFilter] = useState('')
  const [error, setError] = useState('')
  const [busyId, setBusyId] = useState<string | null>(null)
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    let active = true
    membersApi
      .listJoinRequests({ status: statusFilter })
      .then((result) => {
        if (!active) return
        setRequests(result.results)
        setTotal(result.count)
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load join requests.')
      })
    return () => {
      active = false
    }
  }, [statusFilter, reloadToken])

  async function run(id: string, action: () => Promise<unknown>, message = 'Working…') {
    setBusyId(id)
    setError('')
    try {
      await runWithLoading(action, message)
      setReloadToken((token) => token + 1)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The action failed.')
    } finally {
      setBusyId(null)
    }
  }

  async function review(request: JoinRequest, approve: boolean) {
    const result = await confirm({
      title: approve ? 'Approve join request?' : 'Reject join request?',
      description: `${request.user.full_name || request.user.email} will be ${
        approve ? 'added to the team' : 'rejected'
      }.`,
      confirmLabel: approve ? 'Approve request' : 'Reject request',
      tone: approve ? 'default' : 'danger',
      noteLabel: approve ? 'Approval notes (optional)' : 'Reason (optional)',
      notePlaceholder: 'Add context for the record…',
    })
    if (!result.confirmed) return
    await run(
      request.id,
      () =>
        approve
          ? membersApi.approveJoinRequest(request.id, result.note)
          : membersApi.rejectJoinRequest(request.id, result.note),
      approve ? 'Approving request…' : 'Rejecting request…',
    )
  }

  async function withdraw(request: JoinRequest) {
    const result = await confirm({
      title: 'Withdraw this join request?',
      description: 'You can submit another request later.',
      confirmLabel: 'Withdraw request',
      tone: 'danger',
    })
    if (!result.confirmed) return
    await run(request.id, () => membersApi.withdrawJoinRequest(request.id), 'Withdrawing request…')
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <select
          value={statusFilter}
          onChange={(event) => setStatusFilter(event.target.value)}
          className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
        >
          <option value="">All statuses</option>
          <option value="pending">Pending</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
          <option value="withdrawn">Withdrawn</option>
        </select>
        <span className="ml-auto text-xs font-bold text-secondary">{total} request(s)</span>
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <ul className="space-y-3">
        {requests.map((request) => {
          const busy = busyId === request.id
          return (
            <li key={request.id} className="rounded-2xl border border-border bg-light p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-bold">{request.user.full_name || request.user.email}</p>
                  <p className="text-sm text-secondary">{request.user.email}</p>
                  {request.message && <p className="mt-2 text-sm">{request.message}</p>}
                  {request.portfolio_url && (
                    <a
                      href={request.portfolio_url}
                      target="_blank"
                      rel="noreferrer"
                      className="mt-1 inline-block text-xs font-semibold underline underline-offset-4"
                    >
                      Portfolio link
                    </a>
                  )}
                  <p className="mt-2 text-xs text-secondary">
                    <span className="font-bold uppercase">{request.status}</span> ·{' '}
                    {formatDate(request.created_at)}
                    {request.reviewed_by ? ` · reviewed by ${request.reviewed_by.full_name}` : ''}
                  </p>
                  {request.review_notes && (
                    <p className="mt-1 text-xs text-secondary">Notes: {request.review_notes}</p>
                  )}
                </div>

                {request.status === 'pending' && (
                  <div className="flex flex-wrap gap-2">
                    {canManage && (
                      <>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void review(request, true)}
                          className={actionClass}
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void review(request, false)}
                          className={actionClass}
                        >
                          Reject
                        </button>
                      </>
                    )}
                    {request.user.id === user.id && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void withdraw(request)}
                        className={actionClass}
                      >
                        Withdraw
                      </button>
                    )}
                  </div>
                )}
              </div>
            </li>
          )
        })}
        {requests.length === 0 && (
          <li className="rounded-2xl border border-dashed border-border p-6 text-center text-sm text-secondary">
            No join requests found.
          </li>
        )}
      </ul>
    </div>
  )
}

export default JoinRequestsPanel
