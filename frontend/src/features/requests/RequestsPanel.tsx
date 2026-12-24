// src/features/requests/RequestsPanel.tsx
// Workspace panel: submissions review, request link generation, and links.

import { useEffect, useState } from 'react'

import AlertModal from '../../components/ui/AlertModal'
import Modal from '../../components/ui/Modal'
import { clientsApi } from '../clients/api'
import type { ClientSummary } from '../clients/types'
import { requestsApi } from './api'
import { formatAnswer } from './formHelpers'
import type {
  FormLink,
  FormLinkCreated,
  RequestTemplateSummary,
  SubmissionDetail,
  SubmissionStatus,
  SubmissionSummary,
} from './types'
import type { CurrentUser } from '../auth/types'

interface RequestsPanelProps {
  user: CurrentUser
}

type ActionPanel = 'none' | 'clarify' | 'decline' | 'accept' | 'convert'

const statusLabels: Record<SubmissionStatus, string> = {
  new: 'New',
  reviewing: 'Reviewing',
  needs_clarification: 'Needs clarification',
  accepted: 'Accepted',
  declined: 'Declined',
  converted: 'Converted',
}

const statusClasses: Record<SubmissionStatus, string> = {
  new: 'bg-amber-100 text-amber-800',
  reviewing: 'bg-sky-100 text-sky-800',
  needs_clarification: 'bg-orange-100 text-orange-800',
  accepted: 'bg-emerald-100 text-emerald-800',
  declined: 'bg-red-100 text-red-800',
  converted: 'bg-violet-100 text-violet-800',
}

const inputClass =
  'mt-1 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal normal-case tracking-normal outline-none focus:border-gold'

function clientLabel(client: ClientSummary) {
  return `${client.organization_name || client.name}${client.primary_email ? ` · ${client.primary_email}` : ''}`
}

function RequestsPanel({ user }: RequestsPanelProps) {
  const canManage = user.role === 'admin' || user.role === 'co_admin'

  const [submissions, setSubmissions] = useState<SubmissionSummary[]>([])
  const [total, setTotal] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [hasPrevious, setHasPrevious] = useState(false)
  const [page, setPage] = useState(1)
  const [statusFilter, setStatusFilter] = useState('')
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [reloadToken, setReloadToken] = useState(0)

  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [selected, setSelected] = useState<SubmissionDetail | null>(null)
  const [actionPanel, setActionPanel] = useState<ActionPanel>('none')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [actionBusy, setActionBusy] = useState(false)
  const [reviewNotes, setReviewNotes] = useState('')
  const [acceptClientId, setAcceptClientId] = useState('')
  const [confirmDuplicate, setConfirmDuplicate] = useState(false)
  const [convertName, setConvertName] = useState('')

  const [clients, setClients] = useState<ClientSummary[]>([])

  const [linkOpen, setLinkOpen] = useState(false)
  const [templates, setTemplates] = useState<RequestTemplateSummary[]>([])
  const [links, setLinks] = useState<FormLink[]>([])
  const [linkClientId, setLinkClientId] = useState('')
  const [linkTemplateId, setLinkTemplateId] = useState('')
  const [linkExpiryDays, setLinkExpiryDays] = useState('14')
  const [linkMaxSubs, setLinkMaxSubs] = useState('1')
  const [linkUnlimited, setLinkUnlimited] = useState(false)
  const [linkError, setLinkError] = useState('')
  const [linkBusy, setLinkBusy] = useState(false)
  const [createdLink, setCreatedLink] = useState<FormLinkCreated | null>(null)
  const [copied, setCopied] = useState(false)
  const [linkReloadToken, setLinkReloadToken] = useState(0)

  useEffect(() => {
    let active = true
    requestsApi
      .listSubmissions({ status: statusFilter, search, page })
      .then((result) => {
        if (!active) return
        setSubmissions(result.results)
        setTotal(result.count)
        setHasNext(Boolean(result.next))
        setHasPrevious(Boolean(result.previous))
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load submissions.')
      })
    return () => {
      active = false
    }
  }, [statusFilter, search, page, reloadToken])

  useEffect(() => {
    if (!selectedId) return
    let active = true
    requestsApi
      .getSubmission(selectedId)
      .then((submission) => {
        if (!active) return
        setSelected(submission)
      })
      .catch((err: unknown) => {
        if (!active) return
        setActionError(err instanceof Error ? err.message : 'Could not load the submission.')
      })
    return () => {
      active = false
    }
  }, [selectedId, reloadToken])

  useEffect(() => {
    if (!canManage) return
    let active = true
    clientsApi
      .list({})
      .then((result) => {
        if (active) setClients(result.results)
      })
      .catch(() => {
        // Client options are optional for review; errors show on action.
      })
    return () => {
      active = false
    }
  }, [canManage])

  useEffect(() => {
    if (!linkOpen || !canManage) return
    let active = true
    Promise.all([requestsApi.listTemplates(), requestsApi.listLinks({})])
      .then(([templateResult, linkResult]) => {
        if (!active) return
        setTemplates(templateResult.results)
        setLinks(linkResult.results)
        setLinkTemplateId((current) => {
          if (current) return current
          const preferred =
            templateResult.results.find((item) => item.is_default && item.is_active) ??
            templateResult.results.find((item) => item.is_active)
          return preferred?.id ?? ''
        })
      })
      .catch((err: unknown) => {
        if (!active) return
        setLinkError(err instanceof Error ? err.message : 'Could not load link data.')
      })
    return () => {
      active = false
    }
  }, [linkOpen, canManage, linkReloadToken])

  function reload() {
    setReloadToken((token) => token + 1)
  }

  function openSubmission(id: string) {
    setSelectedId(id)
    setSelected(null)
    setActionPanel('none')
    setActionError('')
    setNotice('')
    setReviewNotes('')
    setAcceptClientId('')
    setConfirmDuplicate(false)
    setConvertName('')
  }

  function closeDetail() {
    setSelectedId(null)
    setSelected(null)
    setActionPanel('none')
    setActionError('')
    setNotice('')
  }

  async function runAction(action: () => Promise<SubmissionDetail>, successMessage = '') {
    if (!selected) return
    setActionBusy(true)
    setActionError('')
    setNotice('')
    try {
      const updated = await action()
      setSelected(updated)
      setActionPanel('none')
      setReviewNotes('')
      setAcceptClientId('')
      setConfirmDuplicate(false)
      setConvertName('')
      if (successMessage) setNotice(successMessage)
      reload()
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'The action could not be completed.')
    } finally {
      setActionBusy(false)
    }
  }

  async function handleConvert() {
    if (!selected) return
    setActionBusy(true)
    setActionError('')
    try {
      const project = await requestsApi.convert(selected.id, {
        name: convertName.trim() || undefined,
      })
      setNotice(`Project created: ${project.name}. Open it in the Projects section.`)
      setActionPanel('none')
      setConvertName('')
      const updated = await requestsApi.getSubmission(selected.id)
      setSelected(updated)
      reload()
    } catch (err) {
      setActionError(err instanceof Error ? err.message : 'Could not convert the submission.')
    } finally {
      setActionBusy(false)
    }
  }

  function openLinkModal() {
    setLinkOpen(true)
    setCreatedLink(null)
    setLinkError('')
    setCopied(false)
    setLinkClientId('')
    setLinkExpiryDays('14')
    setLinkMaxSubs('1')
    setLinkUnlimited(false)
    setLinkTemplateId('')
  }

  async function handleCreateLink() {
    if (!linkTemplateId) {
      setLinkError('Select a request template first.')
      return
    }
    setLinkBusy(true)
    setLinkError('')
    try {
      const created = await requestsApi.createLink({
        client: linkClientId || null,
        template: linkTemplateId,
        expires_in_days: Math.max(1, Number(linkExpiryDays) || 14),
        max_submissions: linkUnlimited ? null : Math.max(1, Number(linkMaxSubs) || 1),
      })
      setCreatedLink(created)
      setCopied(false)
      setLinkReloadToken((token) => token + 1)
    } catch (err) {
      setLinkError(err instanceof Error ? err.message : 'Could not create the link.')
    } finally {
      setLinkBusy(false)
    }
  }

  async function handleRevokeLink(id: string) {
    try {
      await requestsApi.revokeLink(id)
      setLinkReloadToken((token) => token + 1)
    } catch (err) {
      setLinkError(err instanceof Error ? err.message : 'Could not revoke the link.')
    }
  }

  function copyLink() {
    if (!createdLink) return
    navigator.clipboard
      .writeText(createdLink.url)
      .then(() => setCopied(true))
      .catch(() => setCopied(false))
  }

  const reviewable =
    selected && ['new', 'reviewing', 'needs_clarification'].includes(selected.status)

  const reviewFooter =
    canManage && selected && reviewable ? (
      <section className="space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wide text-secondary">
              Review actions
            </h3>
            <p className="mt-0.5 text-xs text-secondary">Accept or decline this request here.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            {selected.status === 'new' && (
              <button
                type="button"
                disabled={actionBusy}
                onClick={() =>
                  void runAction(
                    () => requestsApi.startReview(selected.id),
                    'Submission moved to reviewing.',
                  )
                }
                className="rounded-lg border border-dark bg-white px-4 py-2.5 text-xs font-bold transition-colors hover:bg-dark hover:text-white disabled:opacity-60"
              >
                Start review
              </button>
            )}
            {selected.status !== 'needs_clarification' && (
              <button
                type="button"
                onClick={() => setActionPanel('clarify')}
                className="rounded-lg border border-amber-300 bg-amber-50 px-4 py-2.5 text-xs font-bold text-amber-900 transition-colors hover:bg-amber-100"
              >
                Needs clarification
              </button>
            )}
            <button
              type="button"
              onClick={() => setActionPanel('accept')}
              className="rounded-lg border border-emerald-700 bg-emerald-700 px-4 py-2.5 text-xs font-bold text-white shadow-sm transition-colors hover:bg-emerald-800"
            >
              Accept…
            </button>
            <button
              type="button"
              onClick={() => setActionPanel('decline')}
              className="rounded-lg border border-red-700 bg-red-700 px-4 py-2.5 text-xs font-bold text-white shadow-sm transition-colors hover:bg-red-800"
            >
              Decline…
            </button>
          </div>
        </div>

        {(actionPanel === 'clarify' || actionPanel === 'decline') && (
          <div className="space-y-2 rounded-lg border border-border bg-white p-3">
            <label className="block text-xs font-bold uppercase tracking-wide">
              Review notes{actionPanel === 'clarify' ? ' (required)' : ' (optional)'}
              <textarea
                rows={3}
                value={reviewNotes}
                onChange={(event) => setReviewNotes(event.target.value)}
                className={inputClass}
              />
            </label>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={actionBusy}
                onClick={() =>
                  void runAction(
                    () =>
                      actionPanel === 'clarify'
                        ? requestsApi.clarify(selected.id, reviewNotes)
                        : requestsApi.decline(selected.id, reviewNotes),
                    actionPanel === 'clarify'
                      ? 'Clarification request sent to the client.'
                      : 'Request declined.',
                  )
                }
                className="btn-primary px-4 py-2 text-xs disabled:opacity-60"
              >
                {actionPanel === 'clarify' ? 'Request clarification' : 'Decline request'}
              </button>
              <button
                type="button"
                onClick={() => setActionPanel('none')}
                className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold"
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        {actionPanel === 'accept' && (
          <div className="space-y-2 rounded-lg border border-border bg-white p-3">
            {selected.client ? (
              <p className="text-sm">
                This request is already linked to client{' '}
                <span className="font-semibold">{selected.client_name}</span>.
              </p>
            ) : (
              <>
                <label className="block text-xs font-bold uppercase tracking-wide">
                  Link to an existing client (optional)
                  <select
                    value={acceptClientId}
                    onChange={(event) => setAcceptClientId(event.target.value)}
                    className={inputClass}
                  >
                    <option value="">Create a new client from the submission</option>
                    {clients.map((client) => (
                      <option key={client.id} value={client.id}>
                        {clientLabel(client)}
                      </option>
                    ))}
                  </select>
                </label>
                {!acceptClientId && (
                  <label className="flex items-center gap-2 text-xs font-semibold">
                    <input
                      type="checkbox"
                      checked={confirmDuplicate}
                      onChange={(event) => setConfirmDuplicate(event.target.checked)}
                      className="h-4 w-4 accent-[#a17d56]"
                    />
                    Create the client even if the email or phone already exists
                  </label>
                )}
              </>
            )}
            <label className="block text-xs font-bold uppercase tracking-wide">
              Review notes (optional)
              <textarea
                rows={2}
                value={reviewNotes}
                onChange={(event) => setReviewNotes(event.target.value)}
                className={inputClass}
              />
            </label>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={actionBusy}
                onClick={() => {
                  const payload: {
                    client_id?: string | null
                    confirm_duplicate?: boolean
                    review_notes?: string
                  } = { confirm_duplicate: confirmDuplicate }
                  if (!selected.client) payload.client_id = acceptClientId || null
                  if (reviewNotes.trim()) payload.review_notes = reviewNotes.trim()
                  void runAction(
                    () => requestsApi.accept(selected.id, payload),
                    'Request accepted. You can now convert it to a project.',
                  )
                }}
                className="btn-primary px-4 py-2 text-xs disabled:opacity-60"
              >
                Accept request
              </button>
              <button
                type="button"
                onClick={() => setActionPanel('none')}
                className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold"
              >
                Cancel
              </button>
            </div>
          </div>
        )}
      </section>
    ) : undefined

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
            placeholder="Search submissions…"
            className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
          />
          <button type="submit" className="btn-primary px-4 py-2 text-xs">
            Search
          </button>
        </form>

        <select
          value={statusFilter}
          onChange={(event) => {
            setPage(1)
            setStatusFilter(event.target.value)
          }}
          className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
        >
          <option value="">All statuses</option>
          {Object.entries(statusLabels).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>

        <span className="text-xs font-bold text-secondary">{total} submission(s)</span>

        {canManage && (
          <button
            type="button"
            onClick={openLinkModal}
            className="btn-primary ml-auto px-4 py-2 text-xs"
          >
            + Generate request link
          </button>
        )}
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <div className="overflow-hidden rounded-2xl border border-border bg-light">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-sm">
            <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
              <tr>
                <th className="px-4 py-3">Submitter</th>
                <th className="px-4 py-3">Source</th>
                <th className="px-4 py-3">Form</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Client</th>
                <th className="px-4 py-3">Submitted</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {submissions.map((submission) => (
                <tr
                  key={submission.id}
                  onClick={() => openSubmission(submission.id)}
                  className="cursor-pointer transition-colors hover:bg-cream/60"
                >
                  <td className="px-4 py-3">
                    <p className="font-semibold">{submission.submitted_name}</p>
                    <p className="text-xs text-secondary">{submission.submitted_email || '—'}</p>
                  </td>
                  <td className="px-4 py-3 capitalize">
                    {submission.source === 'website' ? 'Website' : 'Link'}
                  </td>
                  <td className="px-4 py-3">
                    <p>{submission.template_name}</p>
                    <p className="text-xs text-secondary">v{submission.version_number}</p>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${
                        statusClasses[submission.status] ?? 'bg-cream text-dark'
                      }`}
                    >
                      {statusLabels[submission.status]}
                    </span>
                  </td>
                  <td className="px-4 py-3">{submission.client_name || '—'}</td>
                  <td className="px-4 py-3 text-xs text-secondary">
                    {new Date(submission.submitted_at).toLocaleString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation()
                        openSubmission(submission.id)
                      }}
                      className="rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold"
                    >
                      Open
                    </button>
                  </td>
                </tr>
              ))}

              {submissions.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-sm text-secondary">
                    No submissions yet. Website form submissions and generated links appear here.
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
          title="Request submission"
          eyebrow="Client requests"
          onClose={closeDetail}
          size="xl"
          footer={reviewFooter}
        >
          {!selected ? (
            <p className="text-sm text-secondary">Loading submission…</p>
          ) : (
            <div className="space-y-4">
              <div className="grid gap-3 text-sm sm:grid-cols-2">
                <div className="rounded-xl border border-border bg-white p-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">Submitter</p>
                  <p className="mt-1 font-semibold">{selected.submitted_name}</p>
                  <p className="text-xs text-secondary">{selected.submitted_email || 'No email'}</p>
                  <p className="text-xs text-secondary">{selected.submitted_phone || 'No phone'}</p>
                </div>
                <div className="rounded-xl border border-border bg-white p-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">Status</p>
                  <p className="mt-1">
                    <span
                      className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${
                        statusClasses[selected.status] ?? 'bg-cream text-dark'
                      }`}
                    >
                      {statusLabels[selected.status]}
                    </span>
                  </p>
                  <p className="mt-1 text-xs text-secondary">
                    {selected.template_name} · v{selected.version_number} ·{' '}
                    {selected.source === 'website' ? 'Website form' : 'Generated link'}
                  </p>
                </div>
                <div className="rounded-xl border border-border bg-white p-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">Submitted</p>
                  <p className="mt-1">{new Date(selected.submitted_at).toLocaleString()}</p>
                  {selected.reviewed_by_email && (
                    <p className="mt-1 text-xs text-secondary">
                      Reviewed by {selected.reviewed_by_email}
                      {selected.reviewed_at
                        ? ` on ${new Date(selected.reviewed_at).toLocaleString()}`
                        : ''}
                    </p>
                  )}
                </div>
                <div className="rounded-xl border border-border bg-white p-3">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">Linked records</p>
                  <p className="mt-1">Client: {selected.client_name || 'Not linked'}</p>
                  <p className="text-xs text-secondary">
                    Project: {selected.converted_project ? 'Converted' : 'Not converted'}
                  </p>
                </div>
              </div>

              {selected.review_notes && (
                <div className="rounded-xl border border-border bg-white p-3 text-sm">
                  <p className="text-xs font-bold uppercase tracking-wide text-secondary">Review notes</p>
                  <p className="mt-1 whitespace-pre-wrap">{selected.review_notes}</p>
                </div>
              )}

              <section>
                <h3 className="text-sm font-bold uppercase tracking-wide text-secondary">Answers</h3>
                <dl className="mt-2 space-y-3">
                  {selected.answers.map((answer) => (
                    <div key={answer.id} className="rounded-xl border border-border bg-white p-3">
                      <dt className="text-xs font-bold uppercase tracking-wide text-secondary">
                        {answer.question_label}
                      </dt>
                      <dd className="mt-1 whitespace-pre-wrap text-sm">
                        {formatAnswer(answer.question_type, answer.answer)}
                      </dd>
                    </div>
                  ))}
                  {selected.answers.length === 0 && (
                    <p className="text-sm text-secondary">No answers recorded.</p>
                  )}
                </dl>
              </section>

              {canManage && selected.status === 'accepted' && (
                <section className="space-y-3 rounded-xl border border-border bg-white p-4">
                  <h3 className="text-sm font-bold uppercase tracking-wide text-secondary">
                    Convert to project
                  </h3>
                  <p className="text-sm text-secondary">
                    Creates a project for the linked client using the submitted details. This can
                    only be done once.
                  </p>
                  <label className="block text-xs font-bold uppercase tracking-wide">
                    Project name (optional)
                    <input
                      value={convertName}
                      onChange={(event) => setConvertName(event.target.value)}
                      placeholder="Uses the submitter and project type by default"
                      className={inputClass}
                    />
                  </label>
                  <button
                    type="button"
                    disabled={actionBusy}
                    onClick={() => void handleConvert()}
                    className="btn-primary px-4 py-2 text-xs disabled:opacity-60"
                  >
                    Convert to project
                  </button>
                </section>
              )}
            </div>
          )}
        </Modal>
      )}

      {linkOpen && (
        <Modal
          title="Generate request link"
          eyebrow="Client requests"
          onClose={() => setLinkOpen(false)}
          size="lg"
        >
          <div className="space-y-4">
            {linkError && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{linkError}</p>}

            {createdLink ? (
              <div className="space-y-3 rounded-xl border border-emerald-300 bg-emerald-50 p-4">
                <p className="text-sm font-semibold text-emerald-900">
                  Link created. Copy it now; the full link is shown only once.
                </p>
                <input
                  readOnly
                  value={createdLink.url}
                  onFocus={(event) => event.currentTarget.select()}
                  className={inputClass}
                />
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={copyLink}
                    className="btn-primary px-4 py-2 text-xs"
                  >
                    {copied ? 'Copied' : 'Copy link'}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setCreatedLink(null)
                      setLinkError('')
                      setLinkClientId('')
                    }}
                    className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold"
                  >
                    Create another link
                  </button>
                </div>
              </div>
            ) : (
              <div className="space-y-3">
                <label className="block text-xs font-bold uppercase tracking-wide">
                  Client (optional)
                  <select
                    value={linkClientId}
                    onChange={(event) => setLinkClientId(event.target.value)}
                    className={inputClass}
                  >
                    <option value="">Prospect (no client record yet)</option>
                    {clients.map((client) => (
                      <option key={client.id} value={client.id}>
                        {clientLabel(client)}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-xs font-bold uppercase tracking-wide">
                  Request template
                  <select
                    value={linkTemplateId}
                    onChange={(event) => setLinkTemplateId(event.target.value)}
                    className={inputClass}
                  >
                    <option value="" disabled>
                      Select a template
                    </option>
                    {templates
                      .filter((template) => template.latest_version_number !== null)
                      .map((template) => (
                        <option key={template.id} value={template.id}>
                          {template.name} (v{template.latest_version_number})
                        </option>
                      ))}
                  </select>
                </label>
                <div className="grid gap-3 sm:grid-cols-2">
                  <label className="block text-xs font-bold uppercase tracking-wide">
                    Expires in (days)
                    <input
                      type="number"
                      min={1}
                      max={365}
                      value={linkExpiryDays}
                      onChange={(event) => setLinkExpiryDays(event.target.value)}
                      className={inputClass}
                    />
                  </label>
                  <label className="block text-xs font-bold uppercase tracking-wide">
                    Maximum submissions
                    <input
                      type="number"
                      min={1}
                      disabled={linkUnlimited}
                      value={linkMaxSubs}
                      onChange={(event) => setLinkMaxSubs(event.target.value)}
                      className={`${inputClass} disabled:opacity-50`}
                    />
                  </label>
                </div>
                <label className="flex items-center gap-2 text-xs font-semibold">
                  <input
                    type="checkbox"
                    checked={linkUnlimited}
                    onChange={(event) => setLinkUnlimited(event.target.checked)}
                    className="h-4 w-4 accent-[#a17d56]"
                  />
                  Allow unlimited submissions until expiry
                </label>
                <button
                  type="button"
                  disabled={linkBusy}
                  onClick={() => void handleCreateLink()}
                  className="btn-primary px-4 py-2 text-xs disabled:opacity-60"
                >
                  {linkBusy ? 'Creating…' : 'Create link'}
                </button>
              </div>
            )}

            <section>
              <h3 className="text-sm font-bold uppercase tracking-wide text-secondary">
                Recent links
              </h3>
              <div className="mt-2 overflow-hidden rounded-xl border border-border bg-white">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[560px] text-left text-xs">
                    <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
                      <tr>
                        <th className="px-3 py-2">Client</th>
                        <th className="px-3 py-2">Template</th>
                        <th className="px-3 py-2">Status</th>
                        <th className="px-3 py-2">Uses</th>
                        <th className="px-3 py-2">Expires</th>
                        <th className="px-3 py-2" />
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {links.map((link) => (
                        <tr key={link.id}>
                          <td className="px-3 py-2">{link.client_name || 'Prospect'}</td>
                          <td className="px-3 py-2">
                            {link.template_name} v{link.version_number}
                          </td>
                          <td className="px-3 py-2 capitalize">{link.status}</td>
                          <td className="px-3 py-2">
                            {link.submission_count}/{link.max_submissions ?? '∞'}
                          </td>
                          <td className="px-3 py-2">
                            {new Date(link.expires_at).toLocaleDateString()}
                          </td>
                          <td className="px-3 py-2 text-right">
                            {link.status === 'active' && (
                              <button
                                type="button"
                                onClick={() => void handleRevokeLink(link.id)}
                                className="rounded-lg border border-border px-2 py-1 font-bold hover:border-red-300 hover:text-red-700"
                              >
                                Revoke
                              </button>
                            )}
                          </td>
                        </tr>
                      ))}
                      {links.length === 0 && (
                        <tr>
                          <td colSpan={6} className="px-3 py-6 text-center text-secondary">
                            No links yet.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </section>
          </div>
        </Modal>
      )}

      {(actionError || notice) && (
        <AlertModal
          title={actionError ? 'Action Failed' : 'Success'}
          tone={actionError ? 'error' : 'success'}
          message={actionError || notice}
          onClose={() => {
            setActionError('')
            setNotice('')
          }}
        />
      )}
    </div>
  )
}

export default RequestsPanel
