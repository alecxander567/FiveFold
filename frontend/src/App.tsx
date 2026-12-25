// src/App.tsx

import { useEffect, useState } from 'react'

import Footer from './components/layout/Footer'
import Navbar from './components/layout/Navbar'
import ConfirmDialogProvider from './components/ui/ConfirmDialogProvider'
import AlertDialogProvider from './components/ui/AlertDialogProvider'
import LoadingDialogProvider from './components/ui/LoadingDialogProvider'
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

function App() {
  const [user, setUser] = useState<CurrentUser | null>(null)
  const [authOpen, setAuthOpen] = useState(false)
  const [dashboardOpen, setDashboardOpen] = useState(false)

  useEffect(() => {
    let active = true
    authApi
      .getCurrentUser()
      .then((current) => {
        if (active) setUser(current)
      })
      .catch(() => {
        if (active) setUser(null)
      })
    return () => {
      active = false
    }
  }, [])

  function handleWorkspaceClick() {
    if (user) setDashboardOpen(true)
    else setAuthOpen(true)
  }

  function handleAuthenticated(current: CurrentUser) {
    setUser(current)
    setAuthOpen(false)
    setDashboardOpen(true)
  }

  async function handleLogout() {
    try {
      await authApi.logout()
    } catch {
      // The session may already be gone; clear local state regardless.
    }
    setUser(null)
    setDashboardOpen(false)
  }

  const content =
    dashboardOpen && user ? (
      <DashboardLayout
        user={user}
        onExit={() => setDashboardOpen(false)}
        onLogout={handleLogout}
      />
    ) : (
      <>
        <Navbar onWorkspaceClick={handleWorkspaceClick} isAuthenticated={Boolean(user)} />
        {decodedRequestToken ? (
          <RequestLink token={decodedRequestToken} />
        ) : isContact ? (
          <Contact />
        ) : isAbout ? (
          <About />
        ) : (
          <Home />
        )}
        <Footer />
        {authOpen && (
          <AuthModal
            onClose={() => setAuthOpen(false)}
            onAuthenticated={handleAuthenticated}
          />
        )}
      </>
    )

  return (
    <ConfirmDialogProvider>
      <LoadingDialogProvider>
        <AlertDialogProvider>{content}</AlertDialogProvider>
      </LoadingDialogProvider>
    </ConfirmDialogProvider>
  )
}

export default App
