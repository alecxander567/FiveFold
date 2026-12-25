// src/features/dashboard/DashboardLayout.tsx
// Authenticated dashboard shell and module navigator.

import { useCallback, useEffect, useState } from 'react'

import Logo from '../../components/layout/Logo'
import { useLoading } from '../../components/ui/loading-context'
import ClientsPanel from '../clients/ClientsPanel'
import MembersPanel from '../members/MembersPanel'
import NotificationsPanel from '../notifications/NotificationsPanel'
import ProjectsPanel from '../projects/ProjectsPanel'
import RequestsPanel from '../requests/RequestsPanel'
import { tasksApi } from '../tasks/api'
import TasksPanel from '../tasks/TasksPanel'
import OverviewPanel from './OverviewPanel'
import { NAV_GROUPS, NAV_ITEMS, getNavItem } from './navigation'
import type { SectionId } from './navigation'
import type { CurrentUser } from '../auth/types'

interface DashboardLayoutProps {
  user: CurrentUser
  onExit: () => void
  onLogout: () => void | Promise<void>
}

const IMPLEMENTED_SECTIONS: SectionId[] = [
  'overview',
  'clients',
  'members',
  'client-requests',
  'projects',
  'tasks',
  'notifications',
]

function DashboardLayout({ user, onExit, onLogout }: DashboardLayoutProps) {
  const { runWithLoading } = useLoading()
  const [active, setActive] = useState<SectionId>('overview')
  const [view, setView] = useState<SectionId>('overview')
  const [taskUnseenCount, setTaskUnseenCount] = useState(0)
  const activeItem = getNavItem(view)
  const isApproved = user.role === 'admin' || user.profile?.approval_status === 'approved'

  const refreshTaskUnseen = useCallback(() => {
    tasksApi
      .getUnseenCount()
      .then((result) => setTaskUnseenCount(result.count))
      .catch(() => {
        // The badge is optional; keep the last known count.
      })
  }, [])

  useEffect(() => {
    refreshTaskUnseen()
  }, [refreshTaskUnseen])

  async function handleSignOut() {
    try {
      await runWithLoading(async () => {
        await onLogout()
      }, 'Signing out…')
    } catch {
      // The session may already be gone; the app clears local state anyway.
    }
  }

  function handleNavigate(section: SectionId) {
    // Highlight every menu entry, but only implemented modules change the view.
    setActive(section)
    if (IMPLEMENTED_SECTIONS.includes(section)) setView(section)
    if (section === 'tasks') refreshTaskUnseen()
  }

  const header = (
    <header className="border-b border-border bg-light">
      <div className="container-custom flex flex-wrap items-center justify-between gap-4 py-4">
        <div className="flex items-center gap-3">
          <Logo onClick={onExit} />
          <span className="text-xs font-bold uppercase tracking-[0.2em] text-secondary">
            Team dashboard
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-sm">
          <span className="rounded-full bg-dark px-3 py-1 text-xs font-bold uppercase text-cream">
            {user.role}
          </span>
          <span className="text-secondary">{user.email}</span>
          <button
            type="button"
            onClick={onExit}
            className="font-semibold underline underline-offset-4"
          >
            Back to site
          </button>
          <button
            type="button"
            onClick={() => void handleSignOut()}
            className="font-semibold underline underline-offset-4"
          >
            Sign out
          </button>
        </div>
      </div>
    </header>
  )

  if (!isApproved) {
    return (
      <main className="min-h-screen bg-cream">
        {header}
        <div className="container-custom py-16">
          <div className="mx-auto max-w-lg rounded-2xl border border-amber-300 bg-amber-50 p-8 text-center">
            <h2 className="text-2xl font-bold">Account pending approval</h2>
            <p className="mt-2 text-sm text-amber-900">
              An Administrator or Co-Administrator must approve your account before you can use the
              workspace.
            </p>
            <div className="mt-5 flex justify-center gap-3">
              <button type="button" onClick={onExit} className="btn-primary">
                Back to site
              </button>
              <button
                type="button"
                onClick={() => void handleSignOut()}
                className="btn-secondary"
              >
                Sign out
              </button>
            </div>
          </div>
        </div>
      </main>
    )
  }

  return (
    <main className="min-h-screen bg-cream">
      {header}

      <div className="container-custom grid gap-6 py-6 lg:grid-cols-[230px_minmax(0,1fr)]">
        <aside>
          <nav className="flex gap-2 overflow-x-auto pb-2 lg:sticky lg:top-4 lg:flex-col lg:overflow-visible lg:pb-0">
            {NAV_GROUPS.map((group) => (
              <div key={group} className="contents lg:block">
                <p className="hidden px-3 pb-1 pt-3 text-[10px] font-bold uppercase tracking-[0.2em] text-secondary lg:block">
                  {group}
                </p>
                {NAV_ITEMS.filter((item) => item.group === group).map((item) => {
                  const Icon = item.icon
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => handleNavigate(item.id)}
                      aria-current={active === item.id ? 'page' : undefined}
                      className={`flex shrink-0 items-center gap-2 rounded-xl px-3 py-2 text-sm font-semibold transition-colors ${
                        active === item.id
                          ? 'bg-dark text-cream'
                          : 'text-secondary hover:bg-light hover:text-dark'
                      }`}
                    >
                      <Icon size={17} />
                      {item.label}
                      {item.id === 'tasks' && taskUnseenCount > 0 && (
                        <span className="ml-auto inline-flex min-w-5 items-center justify-center rounded-full bg-gold px-1.5 py-0.5 text-[10px] font-bold text-white">
                          {taskUnseenCount}
                        </span>
                      )}
                    </button>
                  )
                })}
              </div>
            ))}
          </nav>
        </aside>

        <section className="min-w-0">
          <div className="mb-5">
            <p className="section-label">{activeItem.group}</p>
            <h2 className="text-3xl font-bold tracking-tight">{activeItem.label}</h2>
            <p className="mt-1 text-sm text-secondary">{activeItem.description}</p>
          </div>

          {view === 'overview' && <OverviewPanel user={user} />}
          {view === 'clients' && <ClientsPanel user={user} />}
          {view === 'members' && <MembersPanel user={user} />}
          {view === 'client-requests' && <RequestsPanel user={user} />}
          {view === 'projects' && <ProjectsPanel user={user} />}
          {view === 'tasks' && (
            <TasksPanel
              user={user}
              unseenCount={taskUnseenCount}
              onUnseenCountChange={setTaskUnseenCount}
              onRefreshUnseen={refreshTaskUnseen}
            />
          )}
          {view === 'notifications' && <NotificationsPanel />}
        </section>
      </div>
    </main>
  )
}

export default DashboardLayout
