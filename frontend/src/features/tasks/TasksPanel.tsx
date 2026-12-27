// src/features/tasks/TasksPanel.tsx
// Workspace panel: task list, creation, assignment, status, completion review, and comments.

import { useEffect, useState, type FormEvent } from 'react'

import Modal from '../../components/ui/Modal'
import SearchInput from '../../components/ui/SearchInput'
import { useAlert } from '../../components/ui/alert-context'
import { useLoading } from '../../components/ui/loading-context'
import { useDebouncedValue } from '../../lib/useDebouncedValue'
import { membersApi } from '../members/api'
import type { TeamMember } from '../members/types'
import { projectsApi } from '../projects/api'
import type { ProjectSummary } from '../projects/types'
import { tasksApi } from './api'
import type {
  CompletionStatus,
  TaskDetail,
  TaskPriority,
  TaskStatus,
  TaskSummary,
} from './types'
import type { CurrentUser } from '../auth/types'

interface TasksPanelProps {
  user: CurrentUser
  unseenCount: number
  onUnseenCountChange: (count: number) => void
  onRefreshUnseen: () => void
  onReady?: () => void
}

const statusLabels: Record<TaskStatus, string> = {
  backlog: 'Backlog',
  todo: 'To Do',
  in_progress: 'In Progress',
  blocked: 'Blocked',
  in_review: 'In Review',
  done: 'Done',
  cancelled: 'Cancelled',
}

const statusClasses: Record<TaskStatus, string> = {
  backlog: 'bg-stone-200 text-stone-700',
  todo: 'bg-sky-100 text-sky-800',
  in_progress: 'bg-emerald-100 text-emerald-800',
  blocked: 'bg-amber-100 text-amber-800',
  in_review: 'bg-violet-100 text-violet-800',
  done: 'bg-dark text-cream',
  cancelled: 'bg-red-100 text-red-800',
}

const priorityLabels: Record<TaskPriority, string> = {
  low: 'Low',
  medium: 'Medium',
  high: 'High',
  urgent: 'Urgent',
}

const completionStatusLabels: Record<CompletionStatus, string> = {
  pending: 'Pending review',
  approved: 'Approved',
  declined: 'Declined',
}

const roleLabels: Record<string, string> = {
  admin: 'Administrator',
  co_admin: 'Co-Administrator',
  member: 'Member',
}

function memberLabel(member: TeamMember): string {
  const name = member.full_name?.trim()
  if (name && !name.includes('@')) return name
  return member.profile?.display_name?.trim() || 'Member'
}

// In Review and Done are set by the completion workflow, not by status buttons.
const statusTransitions: Record<TaskStatus, TaskStatus[]> = {
  backlog: ['todo', 'cancelled'],
  todo: ['in_progress', 'cancelled'],
  in_progress: ['blocked', 'cancelled'],
  blocked: ['in_progress', 'cancelled'],
  in_review: [],
  done: [],
  cancelled: [],
}

const submittableStatuses: TaskStatus[] = ['backlog', 'todo', 'in_progress', 'blocked']

const inputClass =
  'mt-1 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal normal-case tracking-normal outline-none focus:border-gold'

function TasksPanel({
  user,
  unseenCount,
  onUnseenCountChange,
  onRefreshUnseen,
  onReady,
}: TasksPanelProps) {
  const isAdmin = user.role === 'admin' || user.role === 'co_admin'
  const { runWithLoading } = useLoading()
  const { showAlert } = useAlert()

  const [tasks, setTasks] = useState<TaskSummary[]>([])
  const [total, setTotal] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [hasPrevious, setHasPrevious] = useState(false)
  const [page, setPage] = useState(1)
  const [statusFilter, setStatusFilter] = useState('')
  const [priorityFilter, setPriorityFilter] = useState('')
  const [projectFilter, setProjectFilter] = useState('')
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search)
  const [error, setError] = useState('')
  const [reloadToken, setReloadToken] = useState(0)
  const [taskView, setTaskView] = useState<'all' | 'mine' | 'members' | 'review'>('all')
  const [todoTask, setTodoTask] = useState<TaskSummary | null>(null)
  const [todoDoc, setTodoDoc] = useState('')

  const [projects, setProjects] = useState<ProjectSummary[]>([])
  const [team, setTeam] = useState<TeamMember[]>([])

  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [selected, setSelected] = useState<TaskDetail | null>(null)
  const [detailError, setDetailError] = useState('')
  const [detailBusy, setDetailBusy] = useState(false)
  const [editForm, setEditForm] = useState({
    title: '',
    description: '',
    priority: 'medium' as TaskPriority,
    assignee: '',
    start_date: '',
    due_date: '',
  })
  const [completionText, setCompletionText] = useState('')
  const [declineNotes, setDeclineNotes] = useState('')
  const [commentText, setCommentText] = useState('')

  const [assignOpen, setAssignOpen] = useState(false)
  const [assignError, setAssignError] = useState('')
  const [assignForm, setAssignForm] = useState({
    project: '',
    assignee: '',
    status: 'todo' as 'backlog' | 'todo',
    priority: 'medium' as TaskPriority,
    start_date: '',
    items: [{ title: '', description: '' }],
  })
  const [viewMember, setViewMember] = useState<TeamMember | null>(null)
  const [viewMemberTasks, setViewMemberTasks] = useState<TaskSummary[]>([])
  const [viewMemberTasksLoadedFor, setViewMemberTasksLoadedFor] = useState('')
  const [viewMemberTasksError, setViewMemberTasksError] = useState('')
  const [assignExistingTasks, setAssignExistingTasks] = useState<TaskSummary[]>([])
  const [assignExistingLoadedKey, setAssignExistingLoadedKey] = useState('')
  const [assignExistingError, setAssignExistingError] = useState('')

  useEffect(() => {
    if (taskView === 'members' || (taskView === 'all' && !projectFilter)) return
    let active = true
    tasksApi
      .list({
        project: projectFilter,
        status: taskView === 'review' ? 'in_review' : statusFilter,
        priority: priorityFilter,
        assignee: taskView === 'mine' ? user.id : undefined,
        search: debouncedSearch.trim(),
        page,
      })
      .then((result) => {
        if (!active) return
        setTasks(result.results)
        setTotal(result.count)
        setHasNext(Boolean(result.next))
        setHasPrevious(Boolean(result.previous))
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load tasks.')
      })
    return () => {
      active = false
    }
  }, [
    projectFilter,
    statusFilter,
    priorityFilter,
    taskView,
    user.id,
    debouncedSearch,
    page,
    reloadToken,
  ])

  useEffect(() => {
    let active = true
    Promise.all([projectsApi.list({}), membersApi.list({})])
      .then(([projectResult, memberResult]) => {
        if (!active) return
        setProjects(projectResult.results)
        setTeam(memberResult.results)
      })
      .catch(() => {
        // Options are optional; task lists still load without them.
      })
      .finally(() => {
        if (active) onReady?.()
      })
    return () => {
      active = false
    }
  }, [onReady])

  useEffect(() => {
    if (!selectedId) return
    let active = true
    tasksApi
      .get(selectedId)
      .then((task) => {
        if (!active) return
        setSelected(task)
        syncEditForm(task)
        setDetailError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setDetailError(err instanceof Error ? err.message : 'Could not load the task.')
      })
    return () => {
      active = false
    }
  }, [selectedId, reloadToken])

  useEffect(() => {
    if (!viewMember || !projectFilter) return
    const memberId = viewMember.id
    const key = `${memberId}:${projectFilter}`
    let active = true
    tasksApi
      .list({ assignee: memberId, project: projectFilter, page: 1 })
      .then((result) => {
        if (!active) return
        setViewMemberTasks(result.results)
        setViewMemberTasksError('')
        setViewMemberTasksLoadedFor(key)
      })
      .catch((err: unknown) => {
        if (!active) return
        setViewMemberTasks([])
        setViewMemberTasksError(
          err instanceof Error ? err.message : 'Could not load the member tasks.',
        )
        setViewMemberTasksLoadedFor(key)
      })
    return () => {
      active = false
    }
  }, [viewMember, projectFilter, reloadToken])

  useEffect(() => {
    if (!assignOpen || !assignForm.assignee || !assignForm.project) return
    const key = `${assignForm.assignee}:${assignForm.project}`
    let active = true
    tasksApi
      .list({
        assignee: assignForm.assignee,
        project: assignForm.project,
        page: 1,
      })
      .then((result) => {
        if (!active) return
        setAssignExistingTasks(result.results)
        setAssignExistingError('')
        setAssignExistingLoadedKey(key)
      })
      .catch((err: unknown) => {
        if (!active) return
        setAssignExistingTasks([])
        setAssignExistingError(
          err instanceof Error ? err.message : 'Could not load the assigned tasks.',
        )
        setAssignExistingLoadedKey(key)
      })
    return () => {
      active = false
    }
  }, [assignOpen, assignForm.assignee, assignForm.project, reloadToken])

  function syncEditForm(task: TaskDetail) {
    setEditForm({
      title: task.title,
      description: task.description,
      priority: task.priority,
      assignee: task.assignee ?? '',
      start_date: task.start_date ?? '',
      due_date: task.due_date ?? '',
    })
  }

  function reload() {
    setReloadToken((token) => token + 1)
    onRefreshUnseen()
  }

  async function openMyTodoList() {
    setTaskView('mine')
    setPage(1)
    if (unseenCount > 0) {
      try {
        await tasksApi.markSeen()
        onUnseenCountChange(0)
      } catch {
        // Keep the badge until the next successful refresh.
      }
    }
  }

  function setDetailTask(task: TaskDetail) {
    setSelected(task)
    syncEditForm(task)
  }

  function openTask(id: string) {
    setSelectedId(id)
    setSelected(null)
    setDetailError('')
    setCompletionText('')
    setDeclineNotes('')
    setCommentText('')
  }

  function closeTask() {
    setSelectedId(null)
    setSelected(null)
    setDetailError('')
  }

  function resetAssignForm(project = '') {
    setAssignExistingTasks([])
    setAssignExistingLoadedKey('')
    setAssignExistingError('')
    setAssignForm({
      project,
      assignee: '',
      status: 'todo',
      priority: 'medium',
      start_date: '',
      items: [{ title: '', description: '' }],
    })
  }

  function openMemberTasks(member: TeamMember) {
    setViewMember(member)
    setViewMemberTasks([])
    setViewMemberTasksLoadedFor('')
    setViewMemberTasksError('')
  }

  function closeMemberTasks() {
    setViewMember(null)
    setViewMemberTasks([])
    setViewMemberTasksLoadedFor('')
    setViewMemberTasksError('')
  }

  function assignForMember(member: TeamMember) {
    resetAssignForm(projectFilter)
    setAssignForm((current) => ({ ...current, assignee: member.id }))
    setAssignError('')
    setViewMember(null)
    setAssignOpen(true)
  }

  function updateAssignItem(index: number, field: 'title' | 'description', value: string) {
    setAssignForm((current) => ({
      ...current,
      items: current.items.map((item, itemIndex) =>
        itemIndex === index ? { ...item, [field]: value } : item,
      ),
    }))
  }

  function addAssignItem() {
    setAssignForm((current) => ({
      ...current,
      items: [...current.items, { title: '', description: '' }],
    }))
  }

  function removeAssignItem(index: number) {
    setAssignForm((current) => ({
      ...current,
      items:
        current.items.length > 1
          ? current.items.filter((_, itemIndex) => itemIndex !== index)
          : current.items,
    }))
  }

  async function handleAssignList(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const items = assignForm.items
      .map((item) => ({ title: item.title.trim(), description: item.description.trim() }))
      .filter((item) => item.title.length > 0)
    if (!assignForm.project || !assignForm.assignee) {
      setAssignError('Choose a project and a member.')
      return
    }
    if (items.length === 0) {
      setAssignError('Add at least one task to the list.')
      return
    }
    setAssignError('')
    const memberName = assignMember ? memberLabel(assignMember) : 'the member'
    try {
      await runWithLoading(
        () =>
          tasksApi.createList({
            project: assignForm.project,
            assignee: assignForm.assignee,
            status: assignForm.status,
            priority: assignForm.priority,
            start_date: assignForm.start_date || null,
            due_date: assignProjectDueDate,
            items,
          }),
        'Assigning tasks…',
      )
      setAssignOpen(false)
      resetAssignForm()
      reload()
      showAlert({
        tone: 'success',
        title: 'Tasks assigned',
        message: `${items.length} task(s) assigned to ${memberName}. The member can now see them in the to-do list.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not assign tasks',
        message: err instanceof Error ? err.message : 'Could not assign the task list.',
      })
    }
  }

  function openTodoTask(task: TaskSummary) {
    setTodoTask(task)
    setTodoDoc('')
  }

  async function handleTodoSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!todoTask || !todoDoc.trim()) return
    const taskTitle = todoTask.title
    try {
      await runWithLoading(
        () => tasksApi.submitCompletion(todoTask.id, todoDoc.trim()),
        'Submitting completion…',
      )
      setTodoTask(null)
      setTodoDoc('')
      reload()
      showAlert({
        tone: 'success',
        title: 'Completion submitted',
        message: `Your completion documentation for "${taskTitle}" was submitted for review.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not submit completion',
        message:
          err instanceof Error ? err.message : 'Could not submit completion documentation.',
      })
    }
  }

  const assignableTeam = team.filter(
    (member) => member.role === 'admin' || member.profile?.approval_status === 'approved',
  )

  const manageableProjects = projects.filter(
    (project) =>
      (isAdmin || project.project_lead === user.id) &&
      project.status !== 'archived' &&
      project.status !== 'cancelled',
  )

  const selectedProject = selected
    ? projects.find((project) => project.id === selected.project)
    : undefined
  const canManageSelected =
    selected !== null && (isAdmin || selectedProject?.project_lead === user.id)
  const isAssignee = selected !== null && selected.assignee === user.id
  const canChangeStatus = canManageSelected || isAssignee
  const canSubmitCompletion =
    selected !== null && isAssignee && submittableStatuses.includes(selected.status)
  const assignMember = assignableTeam.find((member) => member.id === assignForm.assignee)
  const assignMemberName = assignMember ? memberLabel(assignMember) : 'this member'
  const assignProject = manageableProjects.find((project) => project.id === assignForm.project)
  const assignProjectDueDate = assignProject?.target_end_date ?? null
  const viewMemberName = viewMember ? memberLabel(viewMember) : ''
  const needsProject = taskView === 'all' && !projectFilter
  const selectedFilterProject = projects.find((project) => project.id === projectFilter)
  const viewMemberTasksBusy =
    viewMember !== null &&
    Boolean(projectFilter) &&
    viewMemberTasksLoadedFor !== `${viewMember.id}:${projectFilter}`
  const assignExistingKey = `${assignForm.assignee}:${assignForm.project}`
  const assignExistingBusy =
    Boolean(assignForm.assignee && assignForm.project) &&
    assignExistingLoadedKey !== assignExistingKey
  const existingTaskCount =
    assignForm.project && !assignExistingBusy && !assignExistingError
      ? assignExistingTasks.length
      : 0

  async function handleSaveDetails(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected) return
    setDetailBusy(true)
    setDetailError('')
    try {
      const updated = await tasksApi.update(selected.id, {
        title: editForm.title,
        description: editForm.description,
        priority: editForm.priority,
        assignee: editForm.assignee || null,
        start_date: editForm.start_date || null,
        due_date: editForm.due_date || null,
      })
      setDetailTask(updated)
      reload()
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Could not update the task.')
    } finally {
      setDetailBusy(false)
    }
  }

  async function handleDelete() {
    if (!selected) return
    if (!window.confirm(`Delete task "${selected.title}"? This cannot be undone.`)) return
    setDetailBusy(true)
    setDetailError('')
    try {
      await tasksApi.remove(selected.id)
      closeTask()
      reload()
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Could not delete the task.')
    } finally {
      setDetailBusy(false)
    }
  }

  async function handleStatusChange(newStatus: TaskStatus) {
    if (!selected) return
    setDetailBusy(true)
    setDetailError('')
    try {
      const updated = await tasksApi.changeStatus(selected.id, newStatus)
      setDetailTask(updated)
      reload()
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Could not change the status.')
    } finally {
      setDetailBusy(false)
    }
  }

  async function handleSubmitCompletion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected || !completionText.trim()) return
    const taskTitle = selected.title
    setDetailError('')
    try {
      const updated = await runWithLoading(
        () => tasksApi.submitCompletion(selected.id, completionText.trim()),
        'Submitting completion…',
      )
      setDetailTask(updated)
      setCompletionText('')
      reload()
      showAlert({
        tone: 'success',
        title: 'Completion submitted',
        message: `Your completion documentation for "${taskTitle}" was submitted for review.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not submit completion',
        message:
          err instanceof Error ? err.message : 'Could not submit completion documentation.',
      })
    }
  }

  async function handleApprove(completionId: string) {
    if (!selected) return
    const taskTitle = selected.title
    setDetailError('')
    try {
      const updated = await runWithLoading(
        () => tasksApi.approveCompletion(selected.id, completionId),
        'Approving completion…',
      )
      setDetailTask(updated)
      setDeclineNotes('')
      reload()
      showAlert({
        tone: 'success',
        title: 'Completion approved',
        message: `The task "${taskTitle}" is now marked Done.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not approve completion',
        message: err instanceof Error ? err.message : 'Could not approve the completion.',
      })
    }
  }

  async function handleDecline(completionId: string) {
    if (!selected) return
    if (!declineNotes.trim()) {
      showAlert({
        tone: 'error',
        title: 'Review notes required',
        message: 'Add review notes before declining the completion.',
      })
      return
    }
    const taskTitle = selected.title
    setDetailError('')
    try {
      const updated = await runWithLoading(
        () => tasksApi.declineCompletion(selected.id, completionId, declineNotes.trim()),
        'Declining completion…',
      )
      setDetailTask(updated)
      setDeclineNotes('')
      reload()
      showAlert({
        tone: 'success',
        title: 'Completion declined',
        message: `The task "${taskTitle}" returned to In Progress for resubmission.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not decline completion',
        message: err instanceof Error ? err.message : 'Could not decline the completion.',
      })
    }
  }

  async function handleAddComment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!selected || !commentText.trim()) return
    setDetailBusy(true)
    setDetailError('')
    try {
      await tasksApi.addComment(selected.id, commentText.trim())
      setCommentText('')
      reload()
    } catch (err) {
      setDetailError(err instanceof Error ? err.message : 'Could not add the comment.')
    } finally {
      setDetailBusy(false)
    }
  }

  const visibleTransitions = selected
    ? statusTransitions[selected.status].filter(
        (status) => status !== 'cancelled' || canManageSelected,
      )
    : []

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        <button
          type="button"
          onClick={() => {
            setTaskView('all')
            setPage(1)
          }}
          className={`rounded-xl px-4 py-2 text-xs font-bold transition-colors ${
            taskView === 'all'
              ? 'bg-dark text-cream'
              : 'border border-border bg-white text-secondary hover:text-dark'
          }`}
        >
          All tasks
        </button>
        <button
          type="button"
          onClick={() => void openMyTodoList()}
          className={`inline-flex items-center rounded-xl px-4 py-2 text-xs font-bold transition-colors ${
            taskView === 'mine'
              ? 'bg-dark text-cream'
              : 'border border-border bg-white text-secondary hover:text-dark'
          }`}
        >
          My to-do list
          {unseenCount > 0 && (
            <span className="ml-1.5 inline-flex min-w-5 items-center justify-center rounded-full bg-gold px-1.5 py-0.5 text-[10px] font-bold text-white">
              {unseenCount}
            </span>
          )}
        </button>
        <button
          type="button"
          onClick={() => setTaskView('members')}
          className={`rounded-xl px-4 py-2 text-xs font-bold transition-colors ${
            taskView === 'members'
              ? 'bg-dark text-cream'
              : 'border border-border bg-white text-secondary hover:text-dark'
          }`}
        >
          Members
        </button>
        {isAdmin && (
          <button
            type="button"
            onClick={() => {
              setTaskView('review')
              setPage(1)
            }}
            className={`rounded-xl px-4 py-2 text-xs font-bold transition-colors ${
              taskView === 'review'
                ? 'bg-dark text-cream'
                : 'border border-border bg-white text-secondary hover:text-dark'
            }`}
          >
            For review
          </button>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <SearchInput
          value={search}
          onChange={(value) => {
            setPage(1)
            setSearch(value)
          }}
          placeholder="Search tasks…"
        />
        <select
          value={projectFilter}
          aria-label="Project"
          onChange={(event) => {
            setPage(1)
            setProjectFilter(event.target.value)
          }}
          className="rounded-lg border border-border bg-white px-3 py-2 text-sm font-semibold"
        >
          <option value="">Select a project</option>
          {projects.map((project) => (
            <option key={project.id} value={project.id}>
              {project.name}
            </option>
          ))}
        </select>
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
        <select
          value={priorityFilter}
          onChange={(event) => {
            setPage(1)
            setPriorityFilter(event.target.value)
          }}
          className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
        >
          <option value="">All priorities</option>
          {Object.entries(priorityLabels).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
        <span className="text-xs font-bold text-secondary">
          {needsProject ? 'Select a project' : `${total} task(s)`}
        </span>
        {manageableProjects.length > 0 && (
          <button
            type="button"
                          onClick={() => {
                setAssignOpen(true)
                setAssignError('')
                resetAssignForm(projectFilter)
              }}
            className="btn-primary ml-auto px-4 py-2 text-xs"
          >
            + Assign tasks to a member
          </button>
        )}
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <div className="overflow-hidden rounded-2xl border border-border bg-light">
        {needsProject ? (
          <div className="p-10 text-center text-sm text-secondary">
            Select a project from the dropdown to view its tasks.
          </div>
        ) : taskView === 'mine' ? (
          <ul className="divide-y divide-border">
            {tasks.map((task) => {
              const submittable = submittableStatuses.includes(task.status)
              const checked = task.status === 'in_review' || task.status === 'done'
              return (
                <li key={task.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
                  <input
                    type="checkbox"
                    checked={checked}
                    disabled={!submittable}
                    onChange={() => openTodoTask(task)}
                    aria-label={`Submit completion for ${task.title}`}
                    className="h-5 w-5 accent-[#a17d56] disabled:opacity-60"
                  />
                  <div className="min-w-0 flex-1">
                    <p
                      className={`font-semibold ${
                        checked ? 'text-secondary line-through' : ''
                      }`}
                    >
                      {task.title}
                    </p>
                    <p className="text-xs text-secondary">
                      {task.project_name} · Due {task.due_date || '—'}
                    </p>
                  </div>
                  <span
                    className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${
                      statusClasses[task.status] ?? 'bg-cream text-dark'
                    }`}
                  >
                    {statusLabels[task.status]}
                  </span>
                  <button
                    type="button"
                    onClick={() => openTask(task.id)}
                    className="rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold"
                  >
                    Open
                  </button>
                </li>
              )
            })}
            {tasks.length === 0 && (
              <li className="px-4 py-10 text-center text-sm text-secondary">
                No tasks assigned to you.
              </li>
            )}
          </ul>
        ) : taskView === 'members' ? (
          <>
            <div className="border-b border-border bg-cream/60 px-4 py-2 text-xs text-secondary">
              {selectedFilterProject
                ? `Showing tasks in ${selectedFilterProject.name}. Click a member to view their tasks for this project.`
                : 'Select a project in the dropdown to show each member\'s tasks for that project.'}
            </div>
            <div className="overflow-x-auto">
            <table className="w-full min-w-[420px] text-left text-sm">
              <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
                <tr>
                  <th className="px-4 py-3">Member</th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {assignableTeam.map((member) => (
                  <tr key={member.id} className="transition-colors hover:bg-cream/60">
                    <td className="px-4 py-3">
                      <button
                        type="button"
                        onClick={() => openMemberTasks(member)}
                        className="text-left font-semibold underline-offset-4 hover:text-gold hover:underline"
                      >
                        {memberLabel(member)}
                      </button>
                      <p className="text-xs text-secondary">
                        {roleLabels[member.role] ?? member.role}
                      </p>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => openMemberTasks(member)}
                        className="rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold"
                      >
                        View tasks
                      </button>
                    </td>
                  </tr>
                ))}
                {assignableTeam.length === 0 && (
                  <tr>
                    <td colSpan={2} className="px-4 py-10 text-center text-sm text-secondary">
                      No members found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
            </div>
          </>
        ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-sm">
            <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
              <tr>
                <th className="px-4 py-3">Task</th>
                <th className="px-4 py-3">Project</th>
                <th className="px-4 py-3">Assignee</th>
                <th className="px-4 py-3">Priority</th>
                <th className="px-4 py-3">Due date</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {tasks.map((task) => (
                <tr
                  key={task.id}
                  onClick={() => openTask(task.id)}
                  className="cursor-pointer transition-colors hover:bg-cream/60"
                >
                  <td className="px-4 py-3 font-semibold">{task.title}</td>
                  <td className="px-4 py-3">{task.project_name}</td>
                  <td className="px-4 py-3">{task.assignee_name || 'Unassigned'}</td>
                  <td className="px-4 py-3">{priorityLabels[task.priority]}</td>
                  <td className="px-4 py-3 text-xs text-secondary">{task.due_date || '—'}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${
                        statusClasses[task.status] ?? 'bg-cream text-dark'
                      }`}
                    >
                      {statusLabels[task.status]}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation()
                        openTask(task.id)
                      }}
                      className="rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold"
                    >
                      Open
                    </button>
                  </td>
                </tr>
              ))}
              {tasks.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-sm text-secondary">
                    No tasks found.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
        )}
        {taskView !== 'members' && !needsProject && (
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
        )}
      </div>

      {assignOpen && (
        <Modal
          title="Assign tasks to a member"
          eyebrow="Tasks"
          onClose={() => setAssignOpen(false)}
          size="lg"
        >
          <form onSubmit={handleAssignList} className="space-y-4">
            <p className="text-sm text-secondary">
              Choose the project and the member, then add one or more tasks. The member gets
              them as a to-do list.
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-xs font-bold uppercase tracking-wide">
                Project
                <select
                  required
                  value={assignForm.project}
                  onChange={(event) =>
                    setAssignForm({ ...assignForm, project: event.target.value })
                  }
                  className={inputClass}
                >
                  <option value="">Select a project</option>
                  {manageableProjects.map((project) => (
                    <option key={project.id} value={project.id}>
                      {project.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-xs font-bold uppercase tracking-wide">
                Assign to
                <select
                  required
                  value={assignForm.assignee}
                  onChange={(event) =>
                    setAssignForm({ ...assignForm, assignee: event.target.value })
                  }
                  className={inputClass}
                >
                  <option value="">Select a member</option>
                  {assignableTeam.map((member) => (
                    <option key={member.id} value={member.id}>
                      {memberLabel(member)}
                      {member.id === user.id ? ' (you)' : ''}
                    </option>
                  ))}
                </select>
              </label>
            </div>
            {assignForm.assignee && (
              <div className="space-y-2 rounded-xl border border-border bg-cream/60 p-3">
                <p className="text-xs font-bold uppercase tracking-wide text-secondary">
                  {!assignForm.project
                    ? 'Already assigned tasks'
                    : assignExistingBusy
                      ? 'Loading already assigned tasks…'
                      : `Already assigned tasks (${assignExistingTasks.length})`}
                </p>
                {!assignForm.project ? (
                  <p className="text-xs text-secondary">
                    Select a project to see this member's already assigned tasks in it.
                  </p>
                ) : null}
                {assignForm.project && assignExistingError && (
                  <p className="rounded-lg bg-red-50 p-2 text-xs text-red-700">
                    {assignExistingError}
                  </p>
                )}
                {assignForm.project &&
                  !assignExistingBusy &&
                  !assignExistingError &&
                  assignExistingTasks.length === 0 && (
                    <p className="text-xs text-secondary">
                      No tasks assigned in this project yet.
                    </p>
                  )}
                {assignForm.project && !assignExistingBusy && assignExistingTasks.length > 0 && (
                  <ul className="space-y-1">
                    {assignExistingTasks.map((task) => (
                      <li
                        key={task.id}
                        className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-white px-2 py-1.5 text-xs"
                      >
                        <span className="min-w-0 flex-1 font-semibold">{task.title}</span>
                        <span className="text-secondary">{task.project_name}</span>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                            statusClasses[task.status] ?? 'bg-cream text-dark'
                          }`}
                        >
                          {statusLabels[task.status]}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
            <div className="space-y-2 rounded-xl border border-border bg-white p-3">
              <p className="text-xs font-bold uppercase tracking-wide text-secondary">
                {assignForm.assignee
                  ? `Add tasks for ${assignMemberName}`
                  : 'New tasks (select a member above)'}
              </p>
              {assignForm.items.map((item, index) => (
                <div key={index} className="flex flex-wrap items-start gap-2">
                  <input
                    value={item.title}
                    onChange={(event) => updateAssignItem(index, 'title', event.target.value)}
                    placeholder={`Task ${existingTaskCount + index + 1} title`}
                    className="min-w-[160px] flex-1 rounded-lg border border-border bg-white px-3 py-2 text-sm outline-none focus:border-gold"
                  />
                  <input
                    value={item.description}
                    onChange={(event) =>
                      updateAssignItem(index, 'description', event.target.value)
                    }
                    placeholder="Notes (optional)"
                    className="min-w-[160px] flex-1 rounded-lg border border-border bg-white px-3 py-2 text-sm outline-none focus:border-gold"
                  />
                  <button
                    type="button"
                    onClick={() => removeAssignItem(index)}
                    disabled={assignForm.items.length === 1}
                    className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold disabled:opacity-40"
                  >
                    Remove
                  </button>
                </div>
              ))}
              <button
                type="button"
                onClick={addAssignItem}
                className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold"
              >
                + Add task
              </button>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="text-xs font-bold uppercase tracking-wide">
                Status
                <select
                  value={assignForm.status}
                  onChange={(event) =>
                    setAssignForm({
                      ...assignForm,
                      status: event.target.value as 'backlog' | 'todo',
                    })
                  }
                  className={inputClass}
                >
                  <option value="todo">To Do</option>
                  <option value="backlog">Backlog</option>
                </select>
              </label>
              <label className="text-xs font-bold uppercase tracking-wide">
                Priority
                <select
                  value={assignForm.priority}
                  onChange={(event) =>
                    setAssignForm({
                      ...assignForm,
                      priority: event.target.value as TaskPriority,
                    })
                  }
                  className={inputClass}
                >
                  {Object.entries(priorityLabels).map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </label>
              <label className="text-xs font-bold uppercase tracking-wide">
                Start date
                <input
                  type="date"
                  value={assignForm.start_date}
                  onChange={(event) =>
                    setAssignForm({ ...assignForm, start_date: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-xs font-bold uppercase tracking-wide">
                Due date (from project)
                <input
                  type="date"
                  value={assignProjectDueDate ?? ''}
                  disabled
                  className={`${inputClass} bg-cream/70`}
                />
                <span className="mt-1 block text-[11px] font-normal normal-case tracking-normal text-secondary">
                  {assignForm.project
                    ? 'Set automatically from the project target end date.'
                    : 'Choose a project to fill the due date.'}
                </span>
              </label>
            </div>
            {assignError && (
              <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{assignError}</p>
            )}
            <div className="flex gap-2">
              <button type="submit" className="btn-primary px-4 py-2 text-xs">
                Assign list
              </button>
              <button
                type="button"
                onClick={() => setAssignOpen(false)}
                className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold"
              >
                Cancel
              </button>
            </div>
          </form>
        </Modal>
      )}

      {viewMember && (
        <Modal
          title={viewMemberName}
          eyebrow="Member tasks"
          onClose={closeMemberTasks}
          size="lg"
        >
          <div className="space-y-4 text-sm">
            <p className="text-secondary">
              {roleLabels[viewMember.role] ?? viewMember.role}
              {selectedFilterProject ? ` · ${selectedFilterProject.name}` : ''}
            </p>
            {viewMemberTasksError && (
              <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
                {viewMemberTasksError}
              </p>
            )}
            {!projectFilter ? (
              <p className="rounded-2xl border border-border bg-light p-6 text-center text-sm text-secondary">
                Select a project from the dropdown to view this member's tasks for that project.
              </p>
            ) : viewMemberTasksBusy ? (
              <p className="text-sm text-secondary">Loading tasks…</p>
            ) : viewMemberTasks.length === 0 ? (
              <p className="rounded-2xl border border-border bg-light p-6 text-center text-sm text-secondary">
                No tasks assigned to this member
                {selectedFilterProject ? ` in ${selectedFilterProject.name}` : ''} yet.
              </p>
            ) : (
              <ul className="space-y-2">
                {viewMemberTasks.map((task) => (
                  <li
                    key={task.id}
                    className="flex flex-wrap items-center gap-2 rounded-lg border border-border bg-white px-3 py-2"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="font-semibold">{task.title}</p>
                      <p className="text-xs text-secondary">
                        {task.project_name} · Due {task.due_date || '—'}
                      </p>
                    </div>
                    <span
                      className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${
                        statusClasses[task.status] ?? 'bg-cream text-dark'
                      }`}
                    >
                      {statusLabels[task.status]}
                    </span>
                  </li>
                ))}
              </ul>
            )}
            <div className="flex flex-wrap gap-2">
              {manageableProjects.length > 0 ? (
                <button
                  type="button"
                  onClick={() => assignForMember(viewMember)}
                  className="btn-primary px-4 py-2 text-xs"
                >
                  + Add more tasks
                </button>
              ) : null}
              <button
                type="button"
                onClick={closeMemberTasks}
                className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold"
              >
                Close
              </button>
            </div>
          </div>
        </Modal>
      )}

      {todoTask && (
        <Modal
          title="Submit completion"
          eyebrow="My to-do list"
          onClose={() => setTodoTask(null)}
          size="md"
        >
          <form onSubmit={handleTodoSubmit} className="space-y-4">
            <div>
              <p className="font-semibold">{todoTask.title}</p>
              <p className="text-xs text-secondary">{todoTask.project_name}</p>
            </div>
            <label className="block text-xs font-bold uppercase tracking-wide">
              Completion documentation
              <textarea
                required
                rows={4}
                value={todoDoc}
                onChange={(event) => setTodoDoc(event.target.value)}
                placeholder="Describe what you finished for this task."
                className={inputClass}
              />
            </label>
            <div className="flex gap-2">
              <button
                type="submit"
                disabled={!todoDoc.trim()}
                className="btn-primary px-4 py-2 text-xs disabled:opacity-60"
              >
                Submit for review
              </button>
              <button
                type="button"
                onClick={() => setTodoTask(null)}
                className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold"
              >
                Cancel
              </button>
            </div>
          </form>
        </Modal>
      )}

      {selectedId && (
        <Modal title="Task" eyebrow="Tasks" onClose={closeTask} size="lg">
          {!selected ? (
            <p className="text-sm text-secondary">Loading task…</p>
          ) : (
            <div className="space-y-4 text-sm">
              {detailError && (
                <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{detailError}</p>
              )}
              <div>
                <h3 className="text-xl font-bold">{selected.title}</h3>
                <p className="text-secondary">
                  {selected.project_name} ·{' '}
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                      statusClasses[selected.status] ?? 'bg-cream text-dark'
                    }`}
                  >
                    {statusLabels[selected.status]}
                  </span>{' '}
                  · {priorityLabels[selected.priority]} priority
                </p>
              </div>
              {selected.description && (
                <p className="whitespace-pre-wrap leading-relaxed text-secondary">
                  {selected.description}
                </p>
              )}
              <div className="grid gap-2 sm:grid-cols-2">
                <p>
                  <span className="font-semibold">Assignee:</span>{' '}
                  {selected.assignee_name || 'Unassigned'}
                </p>
                <p>
                  <span className="font-semibold">Created by:</span>{' '}
                  {selected.created_by_name || '—'}
                </p>
                <p>
                  <span className="font-semibold">Dates:</span> {selected.start_date || '—'} to{' '}
                  {selected.due_date || '—'}
                </p>
                {selected.completed_at && (
                  <p>
                    <span className="font-semibold">Completed:</span>{' '}
                    {new Date(selected.completed_at).toLocaleString()}
                  </p>
                )}
              </div>

              {canChangeStatus && visibleTransitions.length > 0 && (
                <section className="space-y-2 rounded-xl border border-border bg-white p-4">
                  <h4 className="text-xs font-bold uppercase tracking-wide text-secondary">
                    Change status
                  </h4>
                  <div className="flex flex-wrap gap-2">
                    {visibleTransitions.map((status) => (
                      <button
                        key={status}
                        type="button"
                        disabled={detailBusy}
                        onClick={() => void handleStatusChange(status)}
                        className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold disabled:opacity-60"
                      >
                        Move to {statusLabels[status]}
                      </button>
                    ))}
                  </div>
                  {selected.status === 'in_review' && (
                    <p className="text-xs text-secondary">
                      Waiting for an Administrator or Co-Administrator to review the completion.
                    </p>
                  )}
                </section>
              )}

              {canManageSelected && (
                <section className="space-y-2 rounded-xl border border-border bg-white p-4">
                  <h4 className="text-xs font-bold uppercase tracking-wide text-secondary">
                    Manage task
                  </h4>
                  <form onSubmit={handleSaveDetails} className="grid gap-3 sm:grid-cols-2">
                    <label className="text-xs font-bold uppercase tracking-wide">
                      Title
                      <input
                        required
                        value={editForm.title}
                        onChange={(event) =>
                          setEditForm({ ...editForm, title: event.target.value })
                        }
                        className={inputClass}
                      />
                    </label>
                    <label className="text-xs font-bold uppercase tracking-wide">
                      Priority
                      <select
                        value={editForm.priority}
                        onChange={(event) =>
                          setEditForm({
                            ...editForm,
                            priority: event.target.value as TaskPriority,
                          })
                        }
                        className={inputClass}
                      >
                        {Object.entries(priorityLabels).map(([value, label]) => (
                          <option key={value} value={value}>
                            {label}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="text-xs font-bold uppercase tracking-wide sm:col-span-2">
                      Description
                      <textarea
                        rows={3}
                        value={editForm.description}
                        onChange={(event) =>
                          setEditForm({ ...editForm, description: event.target.value })
                        }
                        className={inputClass}
                      />
                    </label>
                    <label className="text-xs font-bold uppercase tracking-wide">
                      Assignee
                      <select
                        value={editForm.assignee}
                        onChange={(event) =>
                          setEditForm({ ...editForm, assignee: event.target.value })
                        }
                        className={inputClass}
                      >
                        <option value="">Unassigned</option>
                        {assignableTeam.map((member) => (
                          <option key={member.id} value={member.id}>
                            {memberLabel(member)}
                            {member.id === user.id ? ' (you)' : ''}
                          </option>
                        ))}
                      </select>
                    </label>
                    <div className="grid grid-cols-2 gap-2">
                      <label className="text-xs font-bold uppercase tracking-wide">
                        Start date
                        <input
                          type="date"
                          value={editForm.start_date}
                          onChange={(event) =>
                            setEditForm({ ...editForm, start_date: event.target.value })
                          }
                          className={inputClass}
                        />
                      </label>
                      <label className="text-xs font-bold uppercase tracking-wide">
                        Due date
                        <input
                          type="date"
                          value={editForm.due_date}
                          onChange={(event) =>
                            setEditForm({ ...editForm, due_date: event.target.value })
                          }
                          className={inputClass}
                        />
                      </label>
                    </div>
                    <div className="flex flex-wrap gap-2 sm:col-span-2">
                      <button
                        type="submit"
                        disabled={detailBusy}
                        className="btn-primary px-4 py-2 text-xs disabled:opacity-60"
                      >
                        Save changes
                      </button>
                      <button
                        type="button"
                        disabled={detailBusy}
                        onClick={() => void handleDelete()}
                        className="rounded-lg border border-red-200 bg-white px-3 py-2 text-xs font-bold text-red-700 disabled:opacity-60"
                      >
                        Delete task
                      </button>
                    </div>
                    <p className="text-[11px] text-secondary sm:col-span-2">
                      Changing the assignee sends a reassignment notification to the new assignee.
                    </p>
                  </form>
                </section>
              )}

              <section className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wide text-secondary">
                  Completion documentation
                </h4>
                {selected.completions.length === 0 ? (
                  <p className="text-secondary">No completion submissions yet.</p>
                ) : (
                  <ul className="space-y-2">
                    {selected.completions.map((completion) => (
                      <li
                        key={completion.id}
                        className="rounded-lg border border-border bg-white p-3"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="text-xs font-bold uppercase tracking-wide">
                            {completionStatusLabels[completion.status] ?? completion.status}
                          </span>
                          <span className="text-xs text-secondary">
                            Submitted by {completion.submitted_by_name || '—'} ·{' '}
                            {new Date(completion.created_at).toLocaleString()}
                          </span>
                        </div>
                        <p className="mt-2 whitespace-pre-wrap">{completion.documentation}</p>
                        {completion.review_notes && (
                          <p className="mt-2 rounded-lg bg-cream/70 p-2 text-xs">
                            <span className="font-semibold">Review notes:</span>{' '}
                            {completion.review_notes}
                          </p>
                        )}
                        {completion.reviewed_by_email && (
                          <p className="mt-1 text-xs text-secondary">
                            Reviewed by {completion.reviewed_by_name}
                            {completion.reviewed_at
                              ? ` · ${new Date(completion.reviewed_at).toLocaleString()}`
                              : ''}
                          </p>
                        )}
                        {completion.status === 'pending' && isAdmin && (
                          <div className="mt-3 space-y-2 rounded-lg bg-cream/60 p-3">
                            <p className="text-xs font-bold uppercase tracking-wide text-secondary">
                              Review decision
                            </p>
                            <div className="flex flex-wrap gap-2">
                              <button
                                type="button"
                                disabled={detailBusy}
                                onClick={() => void handleApprove(completion.id)}
                                className="btn-primary px-4 py-2 text-xs disabled:opacity-60"
                              >
                                Approve
                              </button>
                            </div>
                            <textarea
                              rows={2}
                              value={declineNotes}
                              onChange={(event) => setDeclineNotes(event.target.value)}
                              placeholder="Review notes (required to decline)"
                              className={inputClass}
                            />
                            <button
                              type="button"
                              disabled={detailBusy}
                              onClick={() => void handleDecline(completion.id)}
                              className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold disabled:opacity-60"
                            >
                              Decline with notes
                            </button>
                          </div>
                        )}
                      </li>
                    ))}
                  </ul>
                )}

                {canSubmitCompletion && (
                  <form
                    onSubmit={handleSubmitCompletion}
                    className="space-y-2 rounded-lg bg-cream/60 p-3"
                  >
                    <label className="block text-xs font-bold uppercase tracking-wide">
                      Submit completion documentation
                      <textarea
                        required
                        rows={3}
                        value={completionText}
                        onChange={(event) => setCompletionText(event.target.value)}
                        placeholder="Describe the work done. This text is required before review."
                        className={inputClass}
                      />
                    </label>
                    <button
                      type="submit"
                      disabled={!completionText.trim()}
                      className="btn-primary px-4 py-2 text-xs disabled:opacity-60"
                    >
                      Submit for review
                    </button>
                  </form>
                )}
                {selected.status === 'in_review' && !canSubmitCompletion && (
                  <p className="text-xs text-secondary">
                    The assignee submitted completion documentation. An Administrator or
                    Co-Administrator must approve or decline it.
                  </p>
                )}
              </section>

              <section className="space-y-2">
                <h4 className="text-xs font-bold uppercase tracking-wide text-secondary">
                  Comments
                </h4>
                {selected.comments.length === 0 ? (
                  <p className="text-secondary">No comments yet.</p>
                ) : (
                  <ul className="space-y-2">
                    {selected.comments.map((comment) => (
                      <li
                        key={comment.id}
                        className="rounded-lg border border-border bg-white p-3"
                      >
                        <p className="text-xs text-secondary">
                          {comment.author_name || '—'} ·{' '}
                          {new Date(comment.created_at).toLocaleString()}
                        </p>
                        <p className="mt-1 whitespace-pre-wrap">{comment.body}</p>
                      </li>
                    ))}
                  </ul>
                )}
                <form onSubmit={handleAddComment} className="space-y-2">
                  <textarea
                    rows={2}
                    value={commentText}
                    onChange={(event) => setCommentText(event.target.value)}
                    placeholder="Add a comment"
                    className={inputClass}
                  />
                  <button
                    type="submit"
                    disabled={detailBusy || !commentText.trim()}
                    className="rounded-lg border border-border bg-white px-3 py-2 text-xs font-bold disabled:opacity-60"
                  >
                    Add comment
                  </button>
                </form>
              </section>
            </div>
          )}
        </Modal>
      )}
    </div>
  )
}

export default TasksPanel
