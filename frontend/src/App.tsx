// src/App.tsx

import { useEffect, useState } from 'react'

import Footer from './components/layout/Footer'
import Navbar from './components/layout/Navbar'
import ConfirmDialogProvider from './components/ui/ConfirmDialogProvider'
import AlertDialogProvider from './components/ui/AlertDialogProvider'
import LoadingDialogProvider from './components/ui/LoadingDialogProvider'
import { useLoading } from './components/ui/loading-context'
import AuthModal from './features/auth/AuthModal'
import { authApi } from './features/auth/api'
import type { CurrentUser } from './features/auth/types'
import DashboardLayout from './features/dashboard/DashboardLayout'
import About from './pages/About'
import Home from './pages/Home'

import Contact from './pages/Contact'
import RequestLink from './pages/RequestLink'
import { isAbout, isContact } from './navigation'

const requestToken = window.location.pathname.match(/^\/request\/([^/]+)\/?$/)?.[1] ?? null
const decodedRequestToken = requestToken ? decodeURIComponent(requestToken) : null

function hasWorkspaceIntent(): boolean {
  const url = new URL(window.location.href)
  return url.searchParams.get('workspace') === '1' || url.hash === '#workspace'
}

let currentAppUrl = window.location.href

function setWorkspaceUrl(open: boolean) {
  const url = new URL(window.location.href)
  if (open) {
    url.searchParams.set('workspace', '1')
    url.hash = ''
  } else {
    url.searchParams.delete('workspace')
  }
  window.history.replaceState({}, '', `${url.pathname}${url.search}${url.hash}`)
  currentAppUrl = window.location.href
}

function setHomeUrl() {
  window.history.replaceState({ siteGuard: true }, '', '/')
  currentAppUrl = window.location.href
  window.scrollTo(0, 0)
}

const workspaceRequested = hasWorkspaceIntent()

function AppContent() {
  const { runWithLoading } = useLoading()
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [authOpen, setAuthOpen] = useState(false)
  const [dashboardOpen, setDashboardOpen] = useState(false)
  const [booting, setBooting] = useState(workspaceRequested)
  const [signedOut, setSignedOut] = useState(false)

  useEffect(() => {
    window.history.pushState({ siteGuard: true }, '', currentAppUrl)
    const keepCurrentPage = () => {
      window.history.pushState({ siteGuard: true }, '', currentAppUrl)
    }
    window.addEventListener('popstate', keepCurrentPage)
    return () => {
      window.removeEventListener('popstate', keepCurrentPage)
    }
  }, [])

  useEffect(() => {
    let active = true
    const loadCurrentUser = async () => {
      try {
        const current = await authApi.getCurrentUser()
        if (!active) return
        setUser(current)
        if (workspaceRequested && current) setDashboardOpen(true)
        if (workspaceRequested && !current) setAuthOpen(true)
      } catch {
        if (!active) return
        setUser(null)
        if (workspaceRequested) setAuthOpen(true)
      } finally {
        if (active) setBooting(false)
      }
    }
    if (workspaceRequested) {
      void runWithLoading(loadCurrentUser, 'Loading workspace…').catch(() => undefined)
    } else {
      void loadCurrentUser()
    }
    return () => {
      active = false
    }
  }, [runWithLoading])

  function handleWorkspaceClick() {
    if (user) {
      setWorkspaceUrl(true)
      setDashboardOpen(true)
    } else {
      setAuthOpen(true)
    }
  }

  function handleAuthenticated(current: CurrentUser) {
    setUser(current)
    setAuthOpen(false)
    setWorkspaceUrl(true)
    setDashboardOpen(true)
  }

  async function handleLogout() {
    try {
      await authApi.logout()
    } catch {
      // The session may already be gone; clear local state regardless.
    }
    setHomeUrl()
    setSignedOut(true)
    setUser(null)
    setDashboardOpen(false)
  }

  if (booting) return null

  if (dashboardOpen && user) {
    return (
      <DashboardLayout
        user={user}
        onExit={() => {
          setDashboardOpen(false)
          window.location.replace('/')
        }}
        onLogout={handleLogout}
        onUserChange={setUser}
      />
    )
  }

  // After signing out, always show the landing page.
  const page = signedOut ? (
    <Home />
  ) : decodedRequestToken ? (
    <RequestLink token={decodedRequestToken} />
  ) : isContact ? (
    <Contact />
  ) : isAbout ? (
    <About />
  ) : (
    <Home />
  )

  return (
    <>
      <Navbar onWorkspaceClick={handleWorkspaceClick} isAuthenticated={Boolean(user)} />
      {page}
      <Footer />
      {authOpen && (
        <AuthModal onClose={() => setAuthOpen(false)} onAuthenticated={handleAuthenticated} />
      )}
    </>
  )
}

function App() {
  return (
    <ConfirmDialogProvider>
      <LoadingDialogProvider>
        <AlertDialogProvider>
          <AppContent />
        </AlertDialogProvider>
      </LoadingDialogProvider>
    </ConfirmDialogProvider>
  )
}

export default App
