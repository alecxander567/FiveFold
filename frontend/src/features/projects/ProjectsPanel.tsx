// src/features/projects/ProjectsPanel.tsx
// Workspace panel: projects list, manual project creation, and project details.

import { useEffect, useState, type FormEvent } from 'react'

import Modal from '../../components/ui/Modal'
import SearchInput from '../../components/ui/SearchInput'
import { useAlert } from '../../components/ui/alert-context'
import { useDebouncedValue } from '../../lib/useDebouncedValue'
import { clientsApi } from '../clients/api'
import type { ClientSummary } from '../clients/types'
import { membersApi } from '../members/api'
import type { TeamMember } from '../members/types'
import { projectsApi } from './api'
import type {
  ProjectDetail,
  ProjectPriority,
  ProjectStatus,
  ProjectSummary,
} from './types'
import type { CurrentUser } from '../auth/types'

interface ProjectsPanelProps {
  user: CurrentUser
  onReady?: () => void
}

const statusLabels: Record<ProjectStatus, string> = {
  draft: 'Draft',
  planning: 'Planning',
  in_progress: 'In Progress',
  on_hold: 'On Hold',
  review: 'Review',
  completed: 'Completed',
  cancelled: 'Cancelled',
  archived: 'Archived',
}

const statusClasses: Record<ProjectStatus, string> = {
  draft: 'bg-stone-200 text-stone-700',
  planning: 'bg-sky-100 text-sky-800',
  in_progress: 'bg-emerald-100 text-emerald-800',
  on_hold: 'bg-amber-100 text-amber-800',
  review: 'bg-violet-100 text-violet-800',
  completed: 'bg-dark text-cream',
  cancelled: 'bg-red-100 text-red-800',
  archived: 'bg-stone-300 text-stone-700',
}

const inputClass =
  'mt-1 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal normal-case tracking-normal outline-none focus:border-gold'

function ProjectsPanel({ user, onReady }: ProjectsPanelProps) {
  const { showAlert } = useAlert()
  const canManage = user.role === 'admin' || user.role === 'co_admin'

  const [projects, setProjects] = useState<ProjectSummary[]>([])
  const [total, setTotal] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [hasPrevious, setHasPrevious] = useState(false)
  const [page, setPage] = useState(1)
  const [statusFilter, setStatusFilter] = useState('')
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search)
  const [error, setError] = useState('')
  const [reloadToken, setReloadToken] = useState(0)

  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [selected, setSelected] = useState<ProjectDetail | null>(null)
  const [detailBusy, setDetailBusy] = useState(false)
  const [statusValue, setStatusValue] = useState<ProjectStatus>('draft')
  const [milestoneTitle, setMilestoneTitle] = useState('')
  const [milestoneDue, setMilestoneDue] = useState('')

  const [createOpen, setCreateOpen] = useState(false)
  const [clients, setClients] = useState<ClientSummary[]>([])
  const [team, setTeam] = useState<TeamMember[]>([])
  const [createBusy, setCreateBusy] = useState(false)
  const [form, setForm] = useState({
    client: '',
    name: '',
    summary: '',
    description: '',
    priority: 'medium' as ProjectPriority,
    start_date: '',
    target_end_date: '',
    project_lead: user.id,
  })

  useEffect(() => {
    let active = true
    projectsApi
      .list({ status: statusFilter, search: debouncedSearch.trim(), page })
      .then((result) => {
        if (!active) return
        setProjects(result.results)
        setTotal(result.count)
        setHasNext(Boolean(result.next))
        setHasPrevious(Boolean(result.previous))
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load projects.')
      })
      .finally(() => {
        if (active) onReady?.()
      })
    return () => {
      active = false
    }
  }, [statusFilter, debouncedSearch, page, reloadToken, onReady])

  useEffect(() => {
    if (!selectedId) return
    let active = true
    projectsApi
      .get(selectedId)
      .then((project) => {
        if (!active) return
        setSelected(project)
        setStatusValue(project.status)
      })
      .catch((err: unknown) => {
        if (!active) return
        setSelectedId(null)
        setSelected(null)
        showAlert({
          tone: 'error',
          title: 'Could not open project',
          message: err instanceof Error ? err.message : 'Could not load the project.',
        })
      })
    return () => {
      active = false
    }
  }, [selectedId, reloadToken, showAlert])

  useEffect(() => {
    if (!createOpen || !canManage) return
    let active = true
    Promise.all([clientsApi.list({}), membersApi.list({})])
      .then(([clientResult, memberResult]) => {
        if (!active) return
        setClients(clientResult.results)
        setTeam(memberResult.results)
      })
      .catch(() => {
        // Options are optional; the create form still shows validation errors.
      })
    return () => {
      active = false
    }
  }, [createOpen, canManage])

  function reload() {
    setReloadToken((token) => token + 1)
  }

  function openProject(id: string) {
    setSelectedId(id)
    setSelected(null)
    setMilestoneTitle('')
    setMilestoneDue('')
  }

  function closeProject() {
    setSelectedId(null)
    setSelected(null)
  }

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setCreateBusy(true)
    try {
      const created = await projectsApi.create({
        client: form.client,
        name: form.name,
        summary: form.summary,
        description: form.description,
        priority: form.priority,
        start_date: form.start_date || null,
        target_end_date: form.target_end_date || null,
        project_lead: form.project_lead || user.id,
      })
      setCreateOpen(false)
      setForm({
        client: '',
        name: '',
        summary: '',
        description: '',
        priority: 'medium',
        start_date: '',
        target_end_date: '',
        project_lead: user.id,
      })
      reload()
      openProject(created.id)
      showAlert({
        tone: 'success',
        title: 'Project created',
        message: `Project "${created.name}" was created.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not create project',
        message: err instanceof Error ? err.message : 'Could not create the project.',
      })
    } finally {
      setCreateBusy(false)
    }
  }

  async function handleStatusChange() {
    if (!selected) return
    setDetailBusy(true)
    try {
      const updated = await projectsApi.changeStatus(selected.id, statusValue)
      setSelected(updated)
      reload()
      showAlert({
        tone: 'success',
        title: 'Project status updated',
        message: `Project "${updated.name}" is now ${statusLabels[updated.status]}.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not change status',
        message: err instanceof Error ? err.message : 'Could not change the status.',
      })
    } finally {
      setDetailBusy(false)
    }
  }

  async function handleArchive(restore: boolean) {
    if (!selected) return
    setDetailBusy(true)
    try {
      const updated = restore
        ? await projectsApi.restore(selected.id)
        : await projectsApi.archive(selected.id)
      setSelected(updated)
      setStatusValue(updated.status)
      reload()
      showAlert({
        tone: 'success',
        title: restore ? 'Project restored' : 'Project archived',
        message: restore
          ? `Project "${updated.name}" was restored to draft.`
          : `Project "${updated.name}" was archived.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: restore ? 'Could not restore project' : 'Could not archive project',
        message: err instanceof Error ? err.message : 'Could not update the project.',
      })
    } finally {
      setDetailBusy(false)
    }
  }

  async function handleAddMilestone() {
    if (!selected || !milestoneTitle.trim()) return
    setDetailBusy(true)
    try {
      await projectsApi.addMilestone(selected.id, {
        title: milestoneTitle.trim(),
        due_date: milestoneDue || null,
      })
      setMilestoneTitle('')
      setMilestoneDue('')
      reload()
      showAlert({
        tone: 'success',
        title: 'Milestone added',
        message: 'The milestone was added to the project.',
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not add milestone',
        message: err instanceof Error ? err.message : 'Could not add the milestone.',
      })
    } finally {
      setDetailBusy(false)
    }
  }

  const canEditSelected =
    canManage || (selected !== null && selected.project_lead === user.id)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <SearchInput
          value={search}
          onChange={(value) => {
            setPage(1)
            setSearch(value)
          }}
          placeholder="Search projects…"
        />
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
        <span className="text-xs font-bold text-secondary">{total} project(s)</span>
        {canManage && (
          <button
            type="button"
            onClick={() => {
              setCreateOpen(true)
              setForm((current) => ({ ...current, project_lead: current.project_lead || user.id }))
            }}
            className="btn-primary ml-auto px-4 py-2 text-xs"
          >
            + New project
          </button>
        )}
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <div className="overflow-hidden rounded-2xl border border-border bg-light">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-sm">
            <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
              <tr>
                <th className="px-4 py-3">Project</th>
                <th className="px-4 py-3">Client</th>
                <th className="px-4 py-3">Lead</th>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Target end</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {projects.map((project) => (
                <tr
                  key={project.id}
                  onClick={() => openProject(project.id)}
                  className="cursor-pointer transition-colors hover:bg-cream/60"
                >
                  <td className="px-4 py-3">
                    <p className="font-semibold">{project.name}</p>
                    {project.summary && <p className="text-xs text-secondary">{project.summary}</p>}
                  </td>
                  <td className="px-4 py-3">{project.client_name}</td>
                  <td className="px-4 py-3">
                    {project.project_lead_email || project.created_by_email || '—'}
                  </td>
                  <td className="px-4 py-3 capitalize">{project.priority}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${
                        statusClasses[project.status] ?? 'bg-cream text-dark'
                      }`}
                    >
                      {statusLabels[project.status]}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs text-secondary">
                    {project.target_end_date || '—'}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation()
                        openProject(project.id)
                      }}
                      className="rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold"
                    >
                      Open
                    </button>
                  </td>
                </tr>
              ))}
              {projects.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-sm text-secondary">
                    No projects found.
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

      {createOpen && (
        <Modal
          title="New project"
          eyebrow="Projects"
          onClose={() => setCreateOpen(false)}
          size="lg"
        >
          <form onSubmit={handleCreate} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-xs font-bold uppercase tracking-wide">
                Client
                <select
                  required
                  value={form.client}
                  onChange={(event) => setForm({ ...form, client: event.target.value })}
                  className={inputClass}
                >
                  <option value="">Select a client</option>
                  {clients.map((client) => (
                    <option key={client.id} value={client.id}>
                      {client.organization_name || client.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-xs font-bold uppercase tracking-wide">
                Project name
                <input
                  required
                  value={form.name}
                  onChange={(event) => setForm({ ...form, name: event.target.value })}
                  className={inputClass}
                />
              </label>
              <label className="text-xs font-bold uppercase tracking-wide sm:col-span-2">
                Summary
                <input
                  value={form.summary}
                  onChange={(event) => setForm({ ...form, summary: event.target.value })}
                  className={inputClass}
                />
              </label>
              <label className="text-xs font-bold uppercase tracking-wide sm:col-span-2">
                Description / scope
                <textarea
                  rows={3}
                  value={form.description}
                  onChange={(event) => setForm({ ...form, description: event.target.value })}
                  className={inputClass}
                />
              </label>
              <label className="text-xs font-bold uppercase tracking-wide">
                Priority
                <select
                  value={form.priority}
                  onChange={(event) =>
                    setForm({ ...form, priority: event.target.value as ProjectPriority })
                  }
                  className={inputClass}
                >
                  <option value="low">Low</option>
                  <option value="medium">Medium</option>
                  <option value="high">High</option>
                  <option value="urgent">Urgent</option>
                </select>
              </label>
              <label className="text-xs font-bold uppercase tracking-wide">
                Project lead
                <select
                  required
                  value={form.project_lead}
                  onChange={(event) => setForm({ ...form, project_lead: event.target.value })}
                  className={inputClass}
                >
                  {!team.some((member) => member.id === user.id) && (
                    <option value={user.id}>{user.full_name || user.email} (you)</option>
                  )}
                  {team.map((member) => (
                    <option key={member.id} value={member.id}>
                      {member.full_name || member.email}
                      {member.id === user.id ? ' (you)' : ''}
                    </option>
                  ))}
                </select>
                <span className="mt-1 block text-[11px] font-normal normal-case tracking-normal text-secondary">
                  Defaults to you, the admin creating this project.
                </span>
              </label>
              <label className="text-xs font-bold uppercase tracking-wide">
                Start date
                <input
                  type="date"
                  value={form.start_date}
                  onChange={(event) => setForm({ ...form, start_date: event.target.value })}
                  className={inputClass}
                />
              </label>
              <label className="text-xs font-bold uppercase tracking-wide">
                Target end date
                <input
                  type="date"
                  value={form.target_end_date}
                  onChange={(event) => setForm({ ...form, target_end_date: event.target.value })}
                  className={inputClass}
                />
              </label>
            </div>
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={createBusy}
                className="btn-primary px-4 py-2 text-xs disabled:opacity-60"
              >
                {createBusy ? 'Creating…' : 'Create project'}
              </button>
              <button
                type="button"
                onClick={() => setCreateOpen(false)}
                className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold"
              >
                Cancel
              </button>
            </div>
          </form>
        </Modal>
      )}

      {selectedId && (
        <Modal title="Project" eyebrow="Projects" onClose={closeProject} size="lg">
          {!selected ? (
            <p className="text-sm text-secondary">Loading project…</p>
          ) : (
            <div className="space-y-4 text-sm">
              <div>
                <h3 className="text-xl font-bold">{selected.name}</h3>
                <p className="text-secondary">
                  {selected.client_name} · {statusLabels[selected.status]} ·{' '}
                  {selected.priority} priority
                </p>
              </div>
              {selected.summary && <p className="font-semibold">{selected.summary}</p>}
              {selected.description && (
                <p className="whitespace-pre-wrap leading-relaxed text-secondary">
                  {selected.description}
                </p>
              )}
              <div className="grid gap-2 sm:grid-cols-2">
                <p>
                  <span className="font-semibold">Project lead:</span>{' '}
                  {selected.project_lead_email || selected.created_by_email || 'Not assigned'}
                </p>
                <p>
                  <span className="font-semibold">Dates:</span>{' '}
                  {selected.start_date || '—'} to {selected.target_end_date || '—'}
                </p>
                {selected.source_submission && (
                  <p>
                    <span className="font-semibold">Source:</span> converted from a request
                  </p>
                )}
                {selected.completed_at && (
                  <p>
                    <span className="font-semibold">Completed:</span>{' '}
                    {new Date(selected.completed_at).toLocaleString()}
                  </p>
                )}
              </div>

              {canEditSelected && (
                <section className="space-y-2 rounded-xl border border-border bg-white p-4">
                  <h4 className="text-xs font-bold uppercase tracking-wide text-secondary">
                    Manage project
                  </h4>
                  <div className="flex flex-wrap items-end gap-2">
                    <label className="text-xs font-bold uppercase tracking-wide">
                      Status
                      <select
                        value={statusValue}
                        onChange={(event) =>
                          setStatusValue(event.target.value as ProjectStatus)
                        }
                        className={inputClass}
                      >
                        {Object.entries(statusLabels).map(([value, label]) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <button
                      type="button"
                      disabled={detailBusy}
                      onClick={() => void handleStatusChange()}
                      className="btn-primary px-4 py-2 text-xs disabled:opacity-60"
                    >
                      Update status
                    </button>
                    {canManage && selected.status !== 'archived' && (
                      <button
                        type="button"
                        disabled={detailBusy}
                        onClick={() => void handleArchive(false)}
                        className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold"
                      >
                        Archive
                      </button>
                    )}
                    {canManage && selected.status === 'archived' && (
                      <button
                        type="button"
                        disabled={detailBusy}
                        onClick={() => void handleArchive(true)}
                        className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold"
                      >
                        Restore to Draft
                      </button>
                    )}
                  </div>
                </section>
              )}

              <section>
                <h4 className="text-xs font-bold uppercase tracking-wide text-secondary">Members</h4>
                {selected.members.length === 0 ? (
                  <p className="mt-1 text-secondary">No project members yet.</p>
                ) : (
                  <ul className="mt-1 space-y-1">
                    {selected.members
                      .filter((member) => !member.left_at)
                      .map((member) => (
                        <li key={member.id}>
                          {member.user_full_name || member.user_email} · {member.project_role}
                        </li>
                      ))}
                  </ul>
                )}
              </section>

              <section className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wide text-secondary">
                  Milestones
                </h4>
                {selected.milestones.length === 0 ? (
                  <p className="text-secondary">No milestones yet.</p>
                ) : (
                  <ul className="space-y-1">
                    {selected.milestones.map((milestone) => (
                      <li key={milestone.id} className="rounded-lg border border-border bg-white p-2">
                        <span className="font-semibold">{milestone.title}</span>
                        <span className="text-xs text-secondary">
                          {' '}
                          · {milestone.status.replace('_', ' ')}
                          {milestone.due_date ? ` · due ${milestone.due_date}` : ''}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
                {canEditSelected && (
                  <div className="flex flex-wrap items-end gap-2 rounded-lg bg-cream/60 p-3">
                    <label className="min-w-[180px] flex-1 text-xs font-bold uppercase tracking-wide">
                      Milestone title
                      <input
                        value={milestoneTitle}
                        onChange={(event) => setMilestoneTitle(event.target.value)}
                        className={inputClass}
                      />
                    </label>
                    <label className="text-xs font-bold uppercase tracking-wide">
                      Due date
                      <input
                        type="date"
                        value={milestoneDue}
                        onChange={(event) => setMilestoneDue(event.target.value)}
                        className={inputClass}
                      />
                    </label>
                    <button
                      type="button"
                      disabled={detailBusy || !milestoneTitle.trim()}
                      onClick={() => void handleAddMilestone()}
                      className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold disabled:opacity-60"
                    >
                      Add milestone
                    </button>
                  </div>
                )}
              </section>
            </div>
          )}
        </Modal>
      )}
    </div>
  )
}

export default ProjectsPanel
