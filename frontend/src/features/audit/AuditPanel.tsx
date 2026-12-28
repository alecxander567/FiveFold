// src/features/audit/AuditPanel.tsx
// Audit workspace panel: restricted security and accountability event log.

import { useEffect, useState } from 'react'

import Modal from '../../components/ui/Modal'
import SearchInput from '../../components/ui/SearchInput'
import { useDebouncedValue } from '../../lib/useDebouncedValue'
import { auditApi } from './api'
import type { AuditEvent } from './types'
import type { CurrentUser } from '../auth/types'

interface AuditPanelProps {
  user: CurrentUser
  onReady?: () => void
}

const AUDIT_ACTIONS = [
  'client.archived',
  'client.contact_added',
  'client.contact_removed',
  'client.contact_updated',
  'client.created',
  'client.note_added',
  'client.note_removed',
  'client.request_accepted',
  'client.request_converted',
  'client.status_changed',
  'client.updated',
  'client_request.accepted',
  'client_request.clarification_requested',
  'client_request.converted',
  'client_request.declined',
  'client_request.link_created',
  'client_request.link_revoked',
  'client_request.review_started',
  'client_request.submission_received',
  'client_request.template_created',
  'client_request.template_updated',
  'client_request.template_version_created',
  'finance.allocation_approved_with_exception',
  'finance.allocation_cancelled',
  'finance.allocation_marked_paid',
  'finance.allocation_proposed',
  'finance.allocation_updated',
  'finance.budget_created',
  'finance.budget_revised',
  'finance.expense_approved',
  'finance.expense_category_created',
  'finance.expense_category_updated',
  'finance.expense_created',
  'finance.expense_rejected',
  'finance.expense_updated',
  'finance.expense_voided',
  'finance.payment_created',
  'finance.payment_status_changed',
  'finance.payment_updated',
  'invitation.accepted',
  'invitation.created',
  'invitation.revoked',
  'member.activated',
  'member.approved',
  'member.rejected',
  'member.role_changed',
  'member.suspended',
  'member_request.approved',
  'member_request.rejected',
  'member_request.submitted',
  'member_request.withdrawn',
  'password_reset.completed',
  'password_reset.requested',
  'portfolio.member_showcase_approved',
  'portfolio.member_showcase_created',
  'portfolio.member_showcase_published',
  'portfolio.member_showcase_rejected',
  'portfolio.member_showcase_submitted',
  'portfolio.member_showcase_unpublished',
  'portfolio.member_showcase_updated',
  'portfolio.project_showcase_approved',
  'portfolio.project_showcase_created',
  'portfolio.project_showcase_published',
  'portfolio.project_showcase_rejected',
  'portfolio.project_showcase_submitted',
  'portfolio.project_showcase_unpublished',
  'portfolio.project_showcase_updated',
  'project.archived',
  'project.created',
  'project.member_added',
  'project.member_removed',
  'project.milestone_created',
  'project.milestone_deleted',
  'project.milestone_updated',
  'project.restored',
  'project.status_changed',
  'project.updated',
  'task.assigned',
  'task.comment_added',
  'task.completion_approved',
  'task.completion_declined',
  'task.completion_submitted',
  'task.created',
  'task.deleted',
  'task.reassigned',
  'task.status_changed',
  'task.updated',
]

const AUDIT_TARGET_TYPES = [
  'client',
  'client_request_submission',
  'finance_expense',
  'finance_expense_category',
  'finance_member_allocation',
  'finance_payment',
  'finance_project_budget',
  'form_link',
  'invitation',
  'member',
  'member_request',
  'portfolio_member_showcase',
  'portfolio_project_showcase',
  'project',
  'request_template',
  'task',
  'template_version',
  'user',
]

function formatJson(value: unknown): string {
  if (value === null || value === undefined) return 'None'
  if (typeof value === 'string') return value
  return JSON.stringify(value, null, 2)
}

function AuditPanel({ user, onReady }: AuditPanelProps) {
  const canView = user.role === 'admin' || user.role === 'co_admin'

  const [events, setEvents] = useState<AuditEvent[]>([])
  const [total, setTotal] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [hasPrevious, setHasPrevious] = useState(false)
  const [page, setPage] = useState(1)
  const [actionFilter, setActionFilter] = useState('')
  const [targetFilter, setTargetFilter] = useState('')
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search)
  const [error, setError] = useState('')

  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [selected, setSelected] = useState<AuditEvent | null>(null)
  const [detailError, setDetailError] = useState('')

  useEffect(() => {
    if (!canView) {
      onReady?.()
      return
    }
    let active = true
    auditApi
      .list({
        action: actionFilter,
        target_type: targetFilter,
        search: debouncedSearch.trim(),
        page,
      })
      .then((result) => {
        if (!active) return
        setEvents(result.results)
        setTotal(result.count)
        setHasNext(Boolean(result.next))
        setHasPrevious(Boolean(result.previous))
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load audit events.')
      })
      .finally(() => {
        if (active) onReady?.()
      })
    return () => {
      active = false
    }
  }, [canView, actionFilter, targetFilter, debouncedSearch, page, onReady])

  useEffect(() => {
    if (!selectedId) return
    let active = true
    auditApi
      .get(selectedId)
      .then((event) => {
        if (!active) return
        setSelected(event)
        setDetailError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setDetailError(err instanceof Error ? err.message : 'Could not load the audit event.')
      })
    return () => {
      active = false
    }
  }, [selectedId])

  if (!canView) {
    return (
      <div className="rounded-2xl border border-amber-300 bg-amber-50 p-6 text-sm text-amber-900">
        Audit log is restricted to Administrators and Co-Administrators.
      </div>
    )
  }

  function openEvent(id: string) {
    setSelectedId(id)
    setSelected(null)
    setDetailError('')
  }

  function closeEvent() {
    setSelectedId(null)
    setSelected(null)
    setDetailError('')
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <SearchInput
          value={search}
          onChange={(value) => {
            setPage(1)
            setSearch(value)
          }}
          placeholder="Search action, target, or actor…"
        />

        <select
          value={actionFilter}
          onChange={(event) => {
            setPage(1)
            setActionFilter(event.target.value)
          }}
          aria-label="Filter by action"
          className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
        >
          <option value="">All actions</option>
          {AUDIT_ACTIONS.map((action) => (
            <option key={action} value={action}>
              {action}
            </option>
          ))}
        </select>

        <select
          value={targetFilter}
          onChange={(event) => {
            setPage(1)
            setTargetFilter(event.target.value)
          }}
          aria-label="Filter by target type"
          className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
        >
          <option value="">All target types</option>
          {AUDIT_TARGET_TYPES.map((targetType) => (
            <option key={targetType} value={targetType}>
              {targetType}
            </option>
          ))}
        </select>

        <span className="text-xs font-bold text-secondary">{total} event(s)</span>
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <div className="overflow-hidden rounded-2xl border border-border bg-light">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-sm">
            <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
              <tr>
                <th className="px-4 py-3">Time</th>
                <th className="px-4 py-3">Actor</th>
                <th className="px-4 py-3">Action</th>
                <th className="px-4 py-3">Target</th>
                <th className="px-4 py-3">Request ID</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {events.map((event) => (
                <tr
                  key={event.id}
                  onClick={() => openEvent(event.id)}
                  className="cursor-pointer transition-colors hover:bg-cream/60"
                >
                  <td className="px-4 py-3 text-xs text-secondary">
                    {new Date(event.created_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3">{event.actor_email || 'System'}</td>
                  <td className="px-4 py-3 font-semibold">{event.action}</td>
                  <td className="px-4 py-3">
                    <p>{event.target_type}</p>
                    <p className="text-xs text-secondary">{event.target_id}</p>
                  </td>
                  <td className="px-4 py-3 text-xs text-secondary">{event.request_id || '—'}</td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={(clickEvent) => {
                        clickEvent.stopPropagation()
                        openEvent(event.id)
                      }}
                      className="rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold"
                    >
                      Open
                    </button>
                  </td>
                </tr>
              ))}

              {events.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-sm text-secondary">
                    No audit events match these filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between border-t border-border px-4 py-3 text-sm">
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

      {selectedId && (
        <Modal
          title="Audit event details"
          eyebrow="Audit"
          onClose={closeEvent}
          size="lg"
          footer={
            <button
              type="button"
              onClick={closeEvent}
              className="rounded-lg border border-border bg-white px-4 py-2 text-xs font-bold"
            >
              Close
            </button>
          }
        >
          {detailError ? (
            <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{detailError}</p>
          ) : !selected ? (
            <p className="text-sm text-secondary">Loading event…</p>
          ) : (
            <div className="space-y-4">
              <div className="grid gap-3 text-sm sm:grid-cols-2">
                <div className="rounded-xl border border-border bg-white p-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">Action</p>
                  <p className="mt-1 font-semibold">{selected.action}</p>
                </div>
                <div className="rounded-xl border border-border bg-white p-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">Actor</p>
                  <p className="mt-1">{selected.actor_email || 'System'}</p>
                </div>
                <div className="rounded-xl border border-border bg-white p-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">Target</p>
                  <p className="mt-1">{selected.target_type}</p>
                  <p className="text-xs text-secondary break-all">{selected.target_id}</p>
                </div>
                <div className="rounded-xl border border-border bg-white p-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">Time</p>
                  <p className="mt-1">{new Date(selected.created_at).toLocaleString()}</p>
                </div>
                <div className="rounded-xl border border-border bg-white p-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">
                    Request ID
                  </p>
                  <p className="mt-1 break-all">{selected.request_id || '—'}</p>
                </div>
                <div className="rounded-xl border border-border bg-white p-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">
                    IP address
                  </p>
                  <p className="mt-1">{selected.ip_address || '—'}</p>
                </div>
              </div>

              <section>
                <h3 className="text-sm font-bold uppercase tracking-wide text-secondary">
                  Before
                </h3>
                <pre className="mt-2 overflow-x-auto whitespace-pre-wrap break-words rounded-xl border border-border bg-white p-3 text-xs">
                  {formatJson(selected.before_json)}
                </pre>
              </section>

              <section>
                <h3 className="text-sm font-bold uppercase tracking-wide text-secondary">
                  After
                </h3>
                <pre className="mt-2 overflow-x-auto whitespace-pre-wrap break-words rounded-xl border border-border bg-white p-3 text-xs">
                  {formatJson(selected.after_json)}
                </pre>
              </section>
            </div>
          )}
        </Modal>
      )}
    </div>
  )
}

export default AuditPanel
