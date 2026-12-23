// src/features/members/MemberDirectory.tsx

import { useEffect, useState } from 'react'

import { useConfirm } from '../../components/ui/confirm-context'
import { useLoading } from '../../components/ui/loading-context'
import { membersApi } from './api'
import type { TeamMember } from './types'
import type { CurrentUser } from '../auth/types'

interface MemberDirectoryProps {
  user: CurrentUser
}

const actionClass =
  'rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold disabled:opacity-50'

function MemberDirectory({ user }: MemberDirectoryProps) {
  const confirm = useConfirm()
  const { runWithLoading } = useLoading()
  const canManage = user.role === 'admin' || user.role === 'co_admin'
  const isAdmin = user.role === 'admin'
  const [members, setMembers] = useState<TeamMember[]>([])
  const [total, setTotal] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [hasPrevious, setHasPrevious] = useState(false)
  const [page, setPage] = useState(1)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [approvalFilter, setApprovalFilter] = useState('')
  const [error, setError] = useState('')
  const [busyId, setBusyId] = useState<string | null>(null)
  const [reloadToken, setReloadToken] = useState(0)

  useEffect(() => {
    let active = true
    membersApi
      .list({ search, approval_status: approvalFilter, page })
      .then((result) => {
        if (!active) return
        setMembers(result.results)
        setTotal(result.count)
        setHasNext(Boolean(result.next))
        setHasPrevious(Boolean(result.previous))
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load members.')
      })
    return () => {
      active = false
    }
  }, [search, approvalFilter, page, reloadToken])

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

  async function rejectMember(member: TeamMember) {
    const result = await confirm({
      title: 'Reject this member?',
      description: `${member.full_name || member.email} will be rejected and deactivated.`,
      confirmLabel: 'Reject member',
      tone: 'danger',
      noteLabel: 'Reason (optional)',
      notePlaceholder: 'Explain the decision…',
    })
    if (!result.confirmed) return
    await run(member.id, () => membersApi.reject(member.id, result.note), 'Rejecting member…')
  }

  async function suspendMember(member: TeamMember) {
    const result = await confirm({
      title: 'Suspend this member?',
      description: `${member.full_name || member.email} will lose access until reactivated.`,
      confirmLabel: 'Suspend member',
      tone: 'danger',
    })
    if (!result.confirmed) return
    await run(member.id, () => membersApi.suspend(member.id), 'Suspending member…')
  }

  async function promoteMember(member: TeamMember) {
    const result = await confirm({
      title: 'Promote to Co-Administrator?',
      description: `${member.full_name || member.email} will get Administrator-level access, except role management.`,
      confirmLabel: 'Promote',
    })
    if (!result.confirmed) return
    await run(member.id, () => membersApi.changeRole(member.id, 'co_admin'), 'Promoting member…')
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <form
          onSubmit={(event) => {
            event.preventDefault()
            setPage(1)
            setSearch(searchInput)
          }}
          className="flex gap-2"
        >
          <input
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search members…"
            className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
          />
          <button type="submit" className="btn-primary px-4 py-2 text-xs">
            Search
          </button>
        </form>
        <select
          value={approvalFilter}
          onChange={(event) => {
            setPage(1)
            setApprovalFilter(event.target.value)
          }}
          className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
        >
          <option value="">All approval states</option>
          <option value="pending">Pending</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
          <option value="suspended">Suspended</option>
        </select>
        <span className="ml-auto text-xs font-bold text-secondary">{total} member(s)</span>
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <ul className="space-y-3">
        {members.map((member) => {
          const approvalStatus = member.profile?.approval_status ?? 'pending'
          const busy = busyId === member.id
          return (
            <li key={member.id} className="rounded-2xl border border-border bg-light p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="font-bold">
                    {member.profile?.display_name || member.full_name || member.email}
                  </p>
                  <p className="text-sm text-secondary">
                    {member.email}
                    {member.profile?.job_title ? ` · ${member.profile.job_title}` : ''}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-2 text-[10px] font-bold uppercase tracking-wide">
                    <span className="rounded-full bg-dark px-2 py-0.5 text-cream">{member.role}</span>
                    <span className="rounded-full bg-cream px-2 py-0.5">{approvalStatus}</span>
                  </div>
                </div>

                {canManage && (
                  <div className="flex flex-wrap gap-2">
                    {approvalStatus === 'pending' && (
                      <>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() =>
                            void run(
                              member.id,
                              () => membersApi.approve(member.id),
                              'Approving member…',
                            )
                          }
                          className={actionClass}
                        >
                          Approve
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void rejectMember(member)}
                          className={actionClass}
                        >
                          Reject
                        </button>
                      </>
                    )}

                    {approvalStatus === 'approved' && member.role !== 'admin' && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void suspendMember(member)}
                        className={actionClass}
                      >
                        Suspend
                      </button>
                    )}

                    {(approvalStatus === 'rejected' || approvalStatus === 'suspended') && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          void run(
                            member.id,
                            () => membersApi.activate(member.id),
                            'Activating member…',
                          )
                        }
                        className={actionClass}
                      >
                        Activate
                      </button>
                    )}

                    {isAdmin && approvalStatus === 'approved' && member.role === 'member' && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => void promoteMember(member)}
                        className={actionClass}
                      >
                        Promote to Co-Admin
                      </button>
                    )}
                  </div>
                )}
              </div>
            </li>
          )
        })}
        {members.length === 0 && (
          <li className="rounded-2xl border border-dashed border-border p-6 text-center text-sm text-secondary">
            No members found.
          </li>
        )}
      </ul>

      <div className="flex items-center justify-between text-sm">
        <button
          type="button"
          disabled={!hasPrevious}
          onClick={() => setPage((current) => Math.max(1, current - 1))}
          className="font-semibold underline underline-offset-4 disabled:opacity-40"
        >
          Previous
        </button>
        <span className="text-xs text-secondary">Page {page}</span>
        <button
          type="button"
          disabled={!hasNext}
          onClick={() => setPage((current) => current + 1)}
          className="font-semibold underline underline-offset-4 disabled:opacity-40"
        >
          Next
        </button>
      </div>
    </div>
  )
}

export default MemberDirectory
