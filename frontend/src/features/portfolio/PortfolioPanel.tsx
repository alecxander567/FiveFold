// src/features/portfolio/PortfolioPanel.tsx
// Portfolio workspace panel: project and member showcases with review and publishing.

import { useCallback, useEffect, useState, type FormEvent } from 'react'

import Modal from '../../components/ui/Modal'
import SearchInput from '../../components/ui/SearchInput'
import { useAlert } from '../../components/ui/alert-context'
import { useConfirm } from '../../components/ui/confirm-context'
import { useLoading } from '../../components/ui/loading-context'
import { useDebouncedValue } from '../../lib/useDebouncedValue'
import { membersApi } from '../members/api'
import type { TeamMember } from '../members/types'
import { projectsApi } from '../projects/api'
import type { ProjectSummary } from '../projects/types'
import { portfolioApi } from './api'
import type {
  MemberShowcase,
  MemberShowcasePayload,
  ProjectShowcase,
  ProjectShowcasePayload,
  ShowcaseStatus,
} from './types'
import type { CurrentUser } from '../auth/types'

interface PortfolioPanelProps {
  user: CurrentUser
  onReady?: () => void
}

type PortfolioTab = 'projects' | 'members'
type ShowcaseKind = 'project' | 'member'

interface RejectTarget {
  kind: ShowcaseKind
  id: string
  label: string
}

const inputClass =
  'mt-1 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal normal-case tracking-normal outline-none focus:border-gold'

const statusClasses: Record<ShowcaseStatus, string> = {
  draft: 'bg-stone-200 text-secondary',
  pending_review: 'bg-amber-100 text-amber-800',
  approved: 'bg-sky-100 text-sky-800',
  rejected: 'bg-red-100 text-red-800',
  published: 'bg-emerald-100 text-emerald-800',
  unpublished: 'bg-stone-300 text-secondary',
}

const statusOptions: ShowcaseStatus[] = [
  'draft',
  'pending_review',
  'approved',
  'rejected',
  'published',
  'unpublished',
]

const editableStatuses: ShowcaseStatus[] = ['draft', 'rejected', 'unpublished']

const emptyProjectForm = {
  project: '',
  public_title: '',
  public_summary: '',
  challenge: '',
  solution: '',
  technology_tags: '',
  cover_image_key: '',
  public_url: '',
}

const emptyMemberForm = {
  user: '',
  public_name: '',
  public_title: '',
  public_bio: '',
  skills: '',
  portfolio_url: '',
}

function splitTags(value: string): string[] {
  return value
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
}

function parseTags(value: string): string[] {
  return splitTags(value)
}

function PortfolioPanel({ user, onReady }: PortfolioPanelProps) {
  const confirm = useConfirm()
  const { runWithLoading } = useLoading()
  const { showAlert } = useAlert()
  const canReview = user.role === 'admin' || user.role === 'co_admin'

  const [tab, setTab] = useState<PortfolioTab>('projects')
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search)
  const [statusFilter, setStatusFilter] = useState('')

  const [projectShowcases, setProjectShowcases] = useState<ProjectShowcase[]>([])
  const [projectTotal, setProjectTotal] = useState(0)
  const [projectPage, setProjectPage] = useState(1)
  const [memberShowcases, setMemberShowcases] = useState<MemberShowcase[]>([])
  const [memberTotal, setMemberTotal] = useState(0)
  const [memberPage, setMemberPage] = useState(1)

  const [projects, setProjects] = useState<ProjectSummary[]>([])
  const [members, setMembers] = useState<TeamMember[]>([])

  const [error, setError] = useState('')
  const [reloadToken, setReloadToken] = useState(0)

  const [projectModalOpen, setProjectModalOpen] = useState(false)
  const [editingProject, setEditingProject] = useState<ProjectShowcase | null>(null)
  const [projectForm, setProjectForm] = useState(emptyProjectForm)

  const [memberModalOpen, setMemberModalOpen] = useState(false)
  const [editingMember, setEditingMember] = useState<MemberShowcase | null>(null)
  const [memberForm, setMemberForm] = useState(emptyMemberForm)

  const [rejectTarget, setRejectTarget] = useState<RejectTarget | null>(null)
  const [reviewNotes, setReviewNotes] = useState('')

  const [consentTarget, setConsentTarget] = useState<ProjectShowcase | null>(null)
  const [consentForm, setConsentForm] = useState({
    client_identifying_content: false,
    client_consent_recorded: false,
    client_consent_reference: '',
  })

  const reload = useCallback(() => setReloadToken((token) => token + 1), [])

  useEffect(() => {
    let active = true
    const completed = projectsApi.list({ status: 'completed' })
    const archived = projectsApi.list({ status: 'archived' })
    const approvedMembers = canReview
      ? membersApi.list({ approval_status: 'approved' })
      : Promise.resolve(null)
    Promise.all([completed, archived, approvedMembers])
      .then(([completedResult, archivedResult, memberResult]) => {
        if (!active) return
        const combined = [...completedResult.results, ...archivedResult.results]
        const seen = new Set<string>()
        setProjects(combined.filter((item) => !seen.has(item.id) && seen.add(item.id)))
        if (memberResult) setMembers(memberResult.results)
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load portfolio options.')
      })
    return () => {
      active = false
    }
  }, [canReview, reloadToken])

  useEffect(() => {
    if (tab !== 'projects') return
    let active = true
    portfolioApi
      .listProjectShowcases({
        status: statusFilter || undefined,
        search: debouncedSearch.trim() || undefined,
        page: projectPage,
      })
      .then((result) => {
        if (!active) return
        setProjectShowcases(result.results)
        setProjectTotal(result.count)
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load project showcases.')
      })
      .finally(() => {
        if (active) onReady?.()
      })
    return () => {
      active = false
    }
  }, [tab, statusFilter, debouncedSearch, projectPage, reloadToken, onReady])

  useEffect(() => {
    if (tab !== 'members') return
    let active = true
    portfolioApi
      .listMemberShowcases({
        status: statusFilter || undefined,
        search: debouncedSearch.trim() || undefined,
        page: memberPage,
      })
      .then((result) => {
        if (!active) return
        setMemberShowcases(result.results)
        setMemberTotal(result.count)
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load member showcases.')
      })
      .finally(() => {
        if (active) onReady?.()
      })
    return () => {
      active = false
    }
  }, [tab, statusFilter, debouncedSearch, memberPage, reloadToken, onReady])

  async function runAction(
    action: () => Promise<unknown>,
    loadingMessage: string,
    successTitle: string,
    successMessage: string,
    errorTitle: string,
  ) {
    try {
      await runWithLoading(action, loadingMessage)
      reload()
      showAlert({ tone: 'success', title: successTitle, message: successMessage })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: errorTitle,
        message: err instanceof Error ? err.message : 'The action failed.',
      })
    }
  }

  function openProjectCreate() {
    setEditingProject(null)
    setProjectForm(emptyProjectForm)
    setProjectModalOpen(true)
  }

  function openProjectEdit(item: ProjectShowcase) {
    setEditingProject(item)
    setProjectForm({
      project: item.project,
      public_title: item.public_title,
      public_summary: item.public_summary,
      challenge: item.challenge,
      solution: item.solution,
      technology_tags: item.technology_tags.join(', '),
      cover_image_key: item.cover_image_key,
      public_url: item.public_url,
    })
    setProjectModalOpen(true)
  }

  function openMemberCreate() {
    setEditingMember(null)
    setMemberForm(emptyMemberForm)
    setMemberModalOpen(true)
  }

  function openMemberEdit(item: MemberShowcase) {
    setEditingMember(item)
    setMemberForm({
      user: item.user,
      public_name: item.public_name,
      public_title: item.public_title,
      public_bio: item.public_bio,
      skills: item.skills.join(', '),
      portfolio_url: item.portfolio_url,
    })
    setMemberModalOpen(true)
  }

  async function handleProjectSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const payload: ProjectShowcasePayload = {
      public_title: projectForm.public_title,
      public_summary: projectForm.public_summary,
      challenge: projectForm.challenge,
      solution: projectForm.solution,
      technology_tags: parseTags(projectForm.technology_tags),
      cover_image_key: projectForm.cover_image_key,
      public_url: projectForm.public_url,
    }
    try {
      await runWithLoading(
        () =>
          editingProject
            ? portfolioApi.updateProjectShowcase(editingProject.id, payload)
            : portfolioApi.createProjectShowcase({
                ...payload,
                project: projectForm.project,
              }),
        editingProject ? 'Saving showcase…' : 'Creating showcase…',
      )
      setProjectModalOpen(false)
      reload()
      showAlert({
        tone: 'success',
        title: editingProject ? 'Project showcase updated' : 'Project showcase created',
        message: editingProject
          ? 'The project showcase changes were saved.'
          : 'The project showcase was created as a draft. Submit it for review when it is ready.',
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: editingProject ? 'Could not update showcase' : 'Could not create showcase',
        message: err instanceof Error ? err.message : 'The action failed.',
      })
    }
  }

  async function handleMemberSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const payload: MemberShowcasePayload = {
      public_name: memberForm.public_name,
      public_title: memberForm.public_title,
      public_bio: memberForm.public_bio,
      skills: parseTags(memberForm.skills),
      portfolio_url: memberForm.portfolio_url,
    }
    try {
      await runWithLoading(
        () =>
          editingMember
            ? portfolioApi.updateMemberShowcase(editingMember.id, payload)
            : portfolioApi.createMemberShowcase({
                ...payload,
                user: memberForm.user || undefined,
              }),
        editingMember ? 'Saving showcase…' : 'Creating showcase…',
      )
      setMemberModalOpen(false)
      reload()
      showAlert({
        tone: 'success',
        title: editingMember ? 'Member showcase updated' : 'Member showcase created',
        message: editingMember
          ? 'The member showcase changes were saved.'
          : 'The member showcase was created as a draft. Submit it for review when it is ready.',
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: editingMember ? 'Could not update showcase' : 'Could not create showcase',
        message: err instanceof Error ? err.message : 'The action failed.',
      })
    }
  }

  async function handleRejectSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!rejectTarget) return
    const notes = reviewNotes.trim()
    if (!notes) {
      showAlert({
        tone: 'error',
        title: 'Review notes required',
        message: 'Write review notes that explain what must change before resubmission.',
      })
      return
    }
    const target = rejectTarget
    try {
      await runWithLoading(async () => {
        if (target.kind === 'project') {
          await portfolioApi.rejectProjectShowcase(target.id, notes)
        } else {
          await portfolioApi.rejectMemberShowcase(target.id, notes)
        }
      }, 'Rejecting showcase…')
      setRejectTarget(null)
      setReviewNotes('')
      reload()
      showAlert({
        tone: 'success',
        title: 'Showcase rejected',
        message: `"${target.label}" was returned to its owner with review notes.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not reject showcase',
        message: err instanceof Error ? err.message : 'The action failed.',
      })
    }
  }

  async function handleConsentSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!consentTarget) return
    const target = consentTarget
    try {
      await runWithLoading(
        () =>
          portfolioApi.recordProjectConsent(target.id, {
            client_identifying_content: consentForm.client_identifying_content,
            client_consent_recorded: consentForm.client_consent_recorded,
            client_consent_reference: consentForm.client_consent_reference,
          }),
        'Recording client consent…',
      )
      setConsentTarget(null)
      reload()
      showAlert({
        tone: 'success',
        title: 'Client consent updated',
        message: consentForm.client_consent_recorded
          ? `Client consent for "${target.public_title || target.project_name}" was recorded.`
          : `Client consent flags for "${target.public_title || target.project_name}" were updated.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not record client consent',
        message: err instanceof Error ? err.message : 'The action failed.',
      })
    }
  }

  function openConsent(item: ProjectShowcase) {
    setConsentTarget(item)
    setConsentForm({
      client_identifying_content: item.client_identifying_content,
      client_consent_recorded: item.client_consent_recorded,
      client_consent_reference: item.client_consent_reference,
    })
  }

  async function confirmAndRun(
    title: string,
    description: string,
    confirmLabel: string,
    action: () => Promise<unknown>,
    loadingMessage: string,
    successTitle: string,
    successMessage: string,
    errorTitle: string,
    tone: 'default' | 'danger' = 'default',
  ) {
    const result = await confirm({ title, description, confirmLabel, tone })
    if (!result.confirmed) return
    await runAction(action, loadingMessage, successTitle, successMessage, errorTitle)
  }

  function handleReject(kind: ShowcaseKind, id: string, label: string) {
    setRejectTarget({ kind, id, label })
    setReviewNotes('')
  }

  const tabButton = (item: PortfolioTab, label: string) => (
    <button
      key={item}
      type="button"
      onClick={() => {
        setTab(item)
        setSearch('')
        setStatusFilter('')
        setProjectPage(1)
        setMemberPage(1)
      }}
      className={`rounded-full px-4 py-1.5 text-xs font-bold uppercase tracking-[0.1em] ${
        tab === item ? 'bg-dark text-cream' : 'bg-light text-secondary hover:bg-cream'
      }`}
    >
      {label}
    </button>
  )

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {tabButton('projects', 'Project showcases')}
          {tabButton('members', 'Member showcases')}
        </div>
        <label className="text-xs font-bold uppercase tracking-[0.15em] text-secondary">
          Status
          <select
            value={statusFilter}
            onChange={(event) => {
              setStatusFilter(event.target.value)
              setProjectPage(1)
              setMemberPage(1)
            }}
            className={inputClass}
          >
            <option value="">All statuses</option>
            {statusOptions.map((status) => (
              <option key={status} value={status}>
                {status.replace('_', ' ')}
              </option>
            ))}
          </select>
        </label>
        <SearchInput
          value={search}
          onChange={(value) => {
            setSearch(value)
            setProjectPage(1)
            setMemberPage(1)
          }}
          placeholder="Search showcases…"
        />
        <div className="ml-auto flex gap-2">
          {tab === 'projects' && (
            <button
              type="button"
              onClick={openProjectCreate}
              className="btn-primary px-4 py-2 text-xs"
            >
              + New project showcase
            </button>
          )}
          {tab === 'members' && (
            <button
              type="button"
              onClick={openMemberCreate}
              className="btn-primary px-4 py-2 text-xs"
            >
              + New member showcase
            </button>
          )}
        </div>
      </div>

      {!canReview && (
        <p className="rounded-lg bg-light p-3 text-sm text-secondary">
          You can draft and submit showcases for yourself or projects you lead. An Administrator
          or Co-Administrator reviews and publishes showcases.
        </p>
      )}

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      {tab === 'projects' && (
        <div className="overflow-hidden rounded-2xl border border-border bg-light">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1050px] text-left text-sm">
              <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
                <tr>
                  <th className="px-4 py-3">Showcase</th>
                  <th className="px-4 py-3">Project</th>
                  <th className="px-4 py-3">Tags</th>
                  <th className="px-4 py-3">Consent</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {projectShowcases.map((item) => (
                  <tr key={item.id}>
                    <td className="px-4 py-3">
                      <p className="font-semibold">{item.public_title || 'Untitled showcase'}</p>
                      {item.public_summary && (
                        <p className="text-xs text-secondary">{item.public_summary}</p>
                      )}
                      {item.review_notes && item.status === 'rejected' && (
                        <p className="mt-1 text-xs text-red-700">Review notes: {item.review_notes}</p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">{item.project_name}</td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {item.technology_tags.map((tag) => (
                          <span
                            key={tag}
                            className="rounded-full bg-cream px-2 py-0.5 text-[10px] font-bold text-secondary"
                          >
                            {tag}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs text-secondary">
                      {item.client_identifying_content ? (
                        <>
                          <p>Client-identifying content</p>
                          <p className={item.client_consent_recorded ? 'text-emerald-700' : 'text-red-700'}>
                            {item.client_consent_recorded
                              ? `Consent recorded${item.client_consent_reference ? `: ${item.client_consent_reference}` : ''}`
                              : 'Consent not recorded'}
                          </p>
                        </>
                      ) : (
                        <p>No client-identifying content</p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${statusClasses[item.status]}`}
                      >
                        {item.status.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-2 text-xs font-semibold">
                        {editableStatuses.includes(item.status) && (
                          <>
                            <button
                              type="button"
                              onClick={() => openProjectEdit(item)}
                              className="text-secondary underline underline-offset-2"
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                void confirmAndRun(
                                  'Submit project showcase',
                                  'Submit this showcase for Administrator review.',
                                  'Submit for review',
                                  () => portfolioApi.submitProjectShowcase(item.id),
                                  'Submitting showcase…',
                                  'Project showcase submitted',
                                  `"${item.public_title || item.project_name}" is now pending review.`,
                                  'Could not submit showcase',
                                )
                              }
                              className="text-sky-700 underline underline-offset-2"
                            >
                              Submit
                            </button>
                          </>
                        )}
                        {canReview && item.status === 'pending_review' && (
                          <>
                            <button
                              type="button"
                              onClick={() =>
                                void confirmAndRun(
                                  'Approve project showcase',
                                  'Approve this showcase. It can then be published from the workspace.',
                                  'Approve',
                                  () => portfolioApi.approveProjectShowcase(item.id),
                                  'Approving showcase…',
                                  'Project showcase approved',
                                  `"${item.public_title || item.project_name}" is approved.`,
                                  'Could not approve showcase',
                                )
                              }
                              className="text-emerald-700 underline underline-offset-2"
                            >
                              Approve
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                handleReject(
                                  'project',
                                  item.id,
                                  item.public_title || item.project_name,
                                )
                              }
                              className="text-red-700 underline underline-offset-2"
                            >
                              Reject
                            </button>
                          </>
                        )}
                        {canReview && item.status === 'approved' && (
                          <button
                            type="button"
                            onClick={() =>
                              void confirmAndRun(
                                'Publish project showcase',
                                item.client_identifying_content && !item.client_consent_recorded
                                  ? 'This showcase has client-identifying content without recorded consent. Publishing will fail until client consent is recorded.'
                                  : 'Publishing makes this showcase visible on the public portfolio endpoints.',
                                'Publish',
                                () => portfolioApi.publishProjectShowcase(item.id),
                                'Publishing showcase…',
                                'Project showcase published',
                                `"${item.public_title || item.project_name}" is now publicly visible.`,
                                'Could not publish showcase',
                              )
                            }
                            className="text-emerald-700 underline underline-offset-2"
                          >
                            Publish
                          </button>
                        )}
                        {canReview && item.status === 'published' && (
                          <button
                            type="button"
                            onClick={() =>
                              void confirmAndRun(
                                'Unpublish project showcase',
                                'Unpublishing removes this showcase from the public portfolio until it is published again.',
                                'Unpublish',
                                () => portfolioApi.unpublishProjectShowcase(item.id),
                                'Unpublishing showcase…',
                                'Project showcase unpublished',
                                `"${item.public_title || item.project_name}" is no longer publicly visible.`,
                                'Could not unpublish showcase',
                                'danger',
                              )
                            }
                            className="text-secondary underline underline-offset-2"
                          >
                            Unpublish
                          </button>
                        )}
                        {canReview && (
                          <button
                            type="button"
                            onClick={() => openConsent(item)}
                            className="text-secondary underline underline-offset-2"
                          >
                            Client consent
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {projectShowcases.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-6 text-center text-sm text-secondary">
                      No project showcases found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-border px-4 py-3 text-xs text-secondary">
            <span>{projectTotal} showcase(s)</span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={projectPage <= 1}
                onClick={() => setProjectPage((page) => Math.max(1, page - 1))}
                className="underline disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={projectPage * 20 >= projectTotal}
                onClick={() => setProjectPage((page) => page + 1)}
                className="underline disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {tab === 'members' && (
        <div className="overflow-hidden rounded-2xl border border-border bg-light">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[1000px] text-left text-sm">
              <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
                <tr>
                  <th className="px-4 py-3">Member</th>
                  <th className="px-4 py-3">Account</th>
                  <th className="px-4 py-3">Skills</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {memberShowcases.map((item) => (
                  <tr key={item.id}>
                    <td className="px-4 py-3">
                      <p className="font-semibold">{item.public_name || 'Unnamed showcase'}</p>
                      {item.public_title && (
                        <p className="text-xs text-secondary">{item.public_title}</p>
                      )}
                      {item.public_bio && (
                        <p className="mt-1 text-xs text-secondary">{item.public_bio}</p>
                      )}
                      {item.portfolio_url && (
                        <a
                          href={item.portfolio_url}
                          target="_blank"
                          rel="noreferrer"
                          className="mt-1 inline-block text-xs font-semibold text-secondary underline underline-offset-2"
                        >
                          Portfolio link
                        </a>
                      )}
                      {item.review_notes && item.status === 'rejected' && (
                        <p className="mt-1 text-xs text-red-700">Review notes: {item.review_notes}</p>
                      )}
                    </td>
                    <td className="px-4 py-3 text-xs">{item.user_email}</td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-1">
                        {item.skills.map((skill) => (
                          <span
                            key={skill}
                            className="rounded-full bg-cream px-2 py-0.5 text-[10px] font-bold text-secondary"
                          >
                            {skill}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${statusClasses[item.status]}`}
                      >
                        {item.status.replace('_', ' ')}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-2 text-xs font-semibold">
                        {editableStatuses.includes(item.status) && (
                          <>
                            <button
                              type="button"
                              onClick={() => openMemberEdit(item)}
                              className="text-secondary underline underline-offset-2"
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                void confirmAndRun(
                                  'Submit member showcase',
                                  'Submit this showcase for Administrator review.',
                                  'Submit for review',
                                  () => portfolioApi.submitMemberShowcase(item.id),
                                  'Submitting showcase…',
                                  'Member showcase submitted',
                                  `"${item.public_name || item.user_email}" is now pending review.`,
                                  'Could not submit showcase',
                                )
                              }
                              className="text-sky-700 underline underline-offset-2"
                            >
                              Submit
                            </button>
                          </>
                        )}
                        {canReview && item.status === 'pending_review' && (
                          <>
                            <button
                              type="button"
                              onClick={() =>
                                void confirmAndRun(
                                  'Approve member showcase',
                                  'Approve this showcase. It can then be published from the workspace.',
                                  'Approve',
                                  () => portfolioApi.approveMemberShowcase(item.id),
                                  'Approving showcase…',
                                  'Member showcase approved',
                                  `"${item.public_name || item.user_email}" is approved.`,
                                  'Could not approve showcase',
                                )
                              }
                              className="text-emerald-700 underline underline-offset-2"
                            >
                              Approve
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                handleReject('member', item.id, item.public_name || item.user_email)
                              }
                              className="text-red-700 underline underline-offset-2"
                            >
                              Reject
                            </button>
                          </>
                        )}
                        {canReview && item.status === 'approved' && (
                          <button
                            type="button"
                            onClick={() =>
                              void confirmAndRun(
                                'Publish member showcase',
                                'Publishing makes this showcase visible on the public portfolio endpoints.',
                                'Publish',
                                () => portfolioApi.publishMemberShowcase(item.id),
                                'Publishing showcase…',
                                'Member showcase published',
                                `"${item.public_name || item.user_email}" is now publicly visible.`,
                                'Could not publish showcase',
                              )
                            }
                            className="text-emerald-700 underline underline-offset-2"
                          >
                            Publish
                          </button>
                        )}
                        {canReview && item.status === 'published' && (
                          <button
                            type="button"
                            onClick={() =>
                              void confirmAndRun(
                                'Unpublish member showcase',
                                'Unpublishing removes this showcase from the public portfolio until it is published again.',
                                'Unpublish',
                                () => portfolioApi.unpublishMemberShowcase(item.id),
                                'Unpublishing showcase…',
                                'Member showcase unpublished',
                                `"${item.public_name || item.user_email}" is no longer publicly visible.`,
                                'Could not unpublish showcase',
                                'danger',
                              )
                            }
                            className="text-secondary underline underline-offset-2"
                          >
                            Unpublish
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {memberShowcases.length === 0 && (
                  <tr>
                    <td colSpan={5} className="px-4 py-6 text-center text-sm text-secondary">
                      No member showcases found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-border px-4 py-3 text-xs text-secondary">
            <span>{memberTotal} showcase(s)</span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={memberPage <= 1}
                onClick={() => setMemberPage((page) => Math.max(1, page - 1))}
                className="underline disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={memberPage * 20 >= memberTotal}
                onClick={() => setMemberPage((page) => page + 1)}
                className="underline disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {projectModalOpen && (
        <Modal
          title={editingProject ? 'Edit project showcase' : 'New project showcase'}
          onClose={() => setProjectModalOpen(false)}
        >
          <form onSubmit={(event) => void handleProjectSubmit(event)} className="space-y-3">
            {!editingProject && (
              <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
                Project (completed or archived)
                <select
                  value={projectForm.project}
                  onChange={(event) =>
                    setProjectForm((form) => ({ ...form, project: event.target.value }))
                  }
                  required
                  className={inputClass}
                >
                  <option value="">Select a project</option>
                  {projects.map((project) => (
                    <option key={project.id} value={project.id}>
                      {project.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Public title
              <input
                value={projectForm.public_title}
                onChange={(event) =>
                  setProjectForm((form) => ({ ...form, public_title: event.target.value }))
                }
                maxLength={200}
                required
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Public summary
              <textarea
                value={projectForm.public_summary}
                onChange={(event) =>
                  setProjectForm((form) => ({ ...form, public_summary: event.target.value }))
                }
                rows={2}
                required
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Challenge
              <textarea
                value={projectForm.challenge}
                onChange={(event) =>
                  setProjectForm((form) => ({ ...form, challenge: event.target.value }))
                }
                rows={2}
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Solution
              <textarea
                value={projectForm.solution}
                onChange={(event) =>
                  setProjectForm((form) => ({ ...form, solution: event.target.value }))
                }
                rows={2}
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Technology tags (comma separated, up to 20)
              <input
                value={projectForm.technology_tags}
                onChange={(event) =>
                  setProjectForm((form) => ({ ...form, technology_tags: event.target.value }))
                }
                placeholder="Django, React, PostgreSQL"
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Cover image key (optional media reference)
              <input
                value={projectForm.cover_image_key}
                onChange={(event) =>
                  setProjectForm((form) => ({ ...form, cover_image_key: event.target.value }))
                }
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Public URL (optional)
              <input
                type="url"
                value={projectForm.public_url}
                onChange={(event) =>
                  setProjectForm((form) => ({ ...form, public_url: event.target.value }))
                }
                placeholder="https://"
                className={inputClass}
              />
            </label>
            <button type="submit" className="btn-primary px-4 py-2 text-sm">
              {editingProject ? 'Save showcase' : 'Create showcase'}
            </button>
          </form>
        </Modal>
      )}

      {memberModalOpen && (
        <Modal
          title={editingMember ? 'Edit member showcase' : 'New member showcase'}
          onClose={() => setMemberModalOpen(false)}
        >
          <form onSubmit={(event) => void handleMemberSubmit(event)} className="space-y-3">
            {!editingMember && canReview && (
              <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
                Member
                <select
                  value={memberForm.user}
                  onChange={(event) =>
                    setMemberForm((form) => ({ ...form, user: event.target.value }))
                  }
                  className={inputClass}
                >
                  <option value="">For myself</option>
                  {members.map((member) => (
                    <option key={member.id} value={member.id}>
                      {member.full_name || member.email}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Public name
              <input
                value={memberForm.public_name}
                onChange={(event) =>
                  setMemberForm((form) => ({ ...form, public_name: event.target.value }))
                }
                maxLength={150}
                required
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Public title
              <input
                value={memberForm.public_title}
                onChange={(event) =>
                  setMemberForm((form) => ({ ...form, public_title: event.target.value }))
                }
                maxLength={150}
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Public bio
              <textarea
                value={memberForm.public_bio}
                onChange={(event) =>
                  setMemberForm((form) => ({ ...form, public_bio: event.target.value }))
                }
                rows={3}
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Skills (comma separated, up to 20)
              <input
                value={memberForm.skills}
                onChange={(event) =>
                  setMemberForm((form) => ({ ...form, skills: event.target.value }))
                }
                placeholder="Django, REST APIs, PostgreSQL"
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Portfolio link (optional, defaults from the join request)
              <input
                type="url"
                value={memberForm.portfolio_url}
                onChange={(event) =>
                  setMemberForm((form) => ({ ...form, portfolio_url: event.target.value }))
                }
                placeholder="https://"
                className={inputClass}
              />
            </label>
            <button type="submit" className="btn-primary px-4 py-2 text-sm">
              {editingMember ? 'Save showcase' : 'Create showcase'}
            </button>
          </form>
        </Modal>
      )}

      {rejectTarget && (
        <Modal
          title={`Reject ${rejectTarget.kind} showcase`}
          onClose={() => setRejectTarget(null)}
        >
          <form onSubmit={(event) => void handleRejectSubmit(event)} className="space-y-3">
            <p className="text-sm text-secondary">
              Rejecting &quot;{rejectTarget.label}&quot; returns it to its owner for changes.
            </p>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Review notes (required)
              <textarea
                value={reviewNotes}
                onChange={(event) => setReviewNotes(event.target.value)}
                rows={3}
                required
                className={inputClass}
              />
            </label>
            <button type="submit" className="btn-primary px-4 py-2 text-sm">
              Reject showcase
            </button>
          </form>
        </Modal>
      )}

      {consentTarget && (
        <Modal
          title="Client consent and identifying content"
          onClose={() => setConsentTarget(null)}
        >
          <form onSubmit={(event) => void handleConsentSubmit(event)} className="space-y-3">
            <p className="text-sm text-secondary">
              Showcases for &quot;{consentTarget.public_title || consentTarget.project_name}&quot;
              that include client-identifying material need recorded client consent before
              publishing.
            </p>
            <label className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                checked={consentForm.client_identifying_content}
                onChange={(event) =>
                  setConsentForm((form) => ({
                    ...form,
                    client_identifying_content: event.target.checked,
                  }))
                }
                className="mt-1"
              />
              <span>This showcase includes client-identifying content</span>
            </label>
            <label className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                checked={consentForm.client_consent_recorded}
                onChange={(event) =>
                  setConsentForm((form) => ({
                    ...form,
                    client_consent_recorded: event.target.checked,
                  }))
                }
                className="mt-1"
              />
              <span>The client has given consent or authorization</span>
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Consent reference (required when consent is recorded)
              <textarea
                value={consentForm.client_consent_reference}
                onChange={(event) =>
                  setConsentForm((form) => ({
                    ...form,
                    client_consent_reference: event.target.value,
                  }))
                }
                rows={2}
                placeholder="e.g. Email approval from client on 2026-12-20"
                className={inputClass}
              />
            </label>
            {consentTarget.client_consent_recorded_by_email && (
              <p className="text-xs text-secondary">
                Last recorded by {consentTarget.client_consent_recorded_by_email}
                {consentTarget.client_consent_recorded_at
                  ? ` on ${new Date(consentTarget.client_consent_recorded_at).toLocaleString()}`
                  : ''}
              </p>
            )}
            <button type="submit" className="btn-primary px-4 py-2 text-sm">
              Save client consent
            </button>
          </form>
        </Modal>
      )}
    </div>
  )
}

export default PortfolioPanel
