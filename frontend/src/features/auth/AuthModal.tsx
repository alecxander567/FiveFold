// src/features/auth/AuthModal.tsx
// Authentication integration: sign in or create an account in a modal.

import { useState } from 'react'
import type { FormEvent } from 'react'
import { Eye, EyeOff } from 'lucide-react'

import Modal from '../../components/ui/Modal'
import { useLoading } from '../../components/ui/loading-context'
import { authApi } from './api'
import type { CurrentUser } from './types'

interface PasswordFieldProps {
  label: string
  value: string
  onChange: (value: string) => void
  autoComplete?: string
  placeholder?: string
}

function PasswordField({ label, value, onChange, autoComplete, placeholder }: PasswordFieldProps) {
  const [visible, setVisible] = useState(false)

  return (
    <label className="block text-sm font-semibold">
      {label}
      <span className="relative mt-1 block">
        <input
          type={visible ? 'text' : 'password'}
          required
          autoComplete={autoComplete}
          placeholder={placeholder}
          value={value}
          onChange={(event) => onChange(event.target.value)}
          className="w-full rounded-lg border border-border bg-white px-4 py-3 pr-12 font-normal outline-none focus:border-gold"
        />
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          aria-label={visible ? 'Hide password' : 'Show password'}
          className="absolute right-3 top-1/2 -translate-y-1/2 rounded p-1 text-secondary transition-colors hover:text-dark"
        >
          {visible ? <EyeOff size={18} /> : <Eye size={18} />}
        </button>
      </span>
    </label>
  )
}

interface AuthModalProps {
  onClose: () => void
  onAuthenticated: (user: CurrentUser) => void
}

type Mode = 'login' | 'register'

function AuthModal({ onClose, onAuthenticated }: AuthModalProps) {
  const { runWithLoading } = useLoading()
  const [mode, setMode] = useState<Mode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      onAuthenticated(
        await runWithLoading(() => authApi.login(email, password), 'Signing you in…'),
      )
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not sign in.')
    } finally {
      setBusy(false)
    }
  }

  async function handleRegister(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (password !== confirmPassword) {
      setError('Passwords do not match.')
      return
    }
    setBusy(true)
    setError('')
    setNotice('')
    try {
      await runWithLoading(
        () =>
          authApi.register({
            email,
            password,
            first_name: firstName,
            last_name: lastName,
          }),
        'Creating your account…',
      )
      setNotice('Account created. An Administrator must approve it before you can use the workspace.')
      setMode('login')
      setPassword('')
      setConfirmPassword('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create the account.')
    } finally {
      setBusy(false)
    }
  }

  function switchMode(nextMode: Mode) {
    setMode(nextMode)
    setError('')
    setNotice('')
  }

  return (
    <Modal
      title={mode === 'login' ? 'Welcome back' : 'Create an account'}
      eyebrow="Team workspace"
      onClose={onClose}
      size="sm"
    >
      <div className="grid grid-cols-2 rounded-xl bg-cream p-1 text-sm font-semibold">
        <button
          type="button"
          onClick={() => switchMode('login')}
          className={`rounded-lg px-3 py-2 transition-colors ${mode === 'login' ? 'bg-white shadow-sm' : 'text-secondary'}`}
        >
          Sign in
        </button>
        <button
          type="button"
          onClick={() => switchMode('register')}
          className={`rounded-lg px-3 py-2 transition-colors ${mode === 'register' ? 'bg-white shadow-sm' : 'text-secondary'}`}
        >
          Register
        </button>
      </div>

      {notice && <p className="mt-4 rounded-lg bg-emerald-50 p-3 text-sm text-emerald-800">{notice}</p>}
      {error && <p className="mt-4 rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      {mode === 'login' ? (
        <form onSubmit={handleLogin} className="mt-4 space-y-3">
          <label className="block text-sm font-semibold">
            Email
            <input
              type="email"
              required
              autoFocus
              placeholder="you@company.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="mt-1 w-full rounded-lg border border-border bg-white px-4 py-3 font-normal outline-none focus:border-gold"
            />
          </label>
          <PasswordField
            label="Password"
            value={password}
            onChange={setPassword}
            autoComplete="current-password"
            placeholder="Enter your password"
          />
          <div className="flex justify-end">
            <button
              type="button"
              disabled
              title="Password reset is coming soon"
              className="text-xs font-semibold text-dark underline underline-offset-4 disabled:cursor-not-allowed"
            >
              Forgot password?
            </button>
          </div>
          <button type="submit" disabled={busy} className="btn-primary w-full disabled:opacity-60">
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      ) : (
        <form onSubmit={handleRegister} className="mt-4 space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <label className="block text-sm font-semibold">
              First name
              <input
                placeholder="Jane"
                value={firstName}
                onChange={(event) => setFirstName(event.target.value)}
                className="mt-1 w-full rounded-lg border border-border bg-white px-4 py-3 font-normal outline-none focus:border-gold"
              />
            </label>
            <label className="block text-sm font-semibold">
              Last name
              <input
                placeholder="Doe"
                value={lastName}
                onChange={(event) => setLastName(event.target.value)}
                className="mt-1 w-full rounded-lg border border-border bg-white px-4 py-3 font-normal outline-none focus:border-gold"
              />
            </label>
          </div>
          <label className="block text-sm font-semibold">
            Email
            <input
              type="email"
              required
              placeholder="you@company.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="mt-1 w-full rounded-lg border border-border bg-white px-4 py-3 font-normal outline-none focus:border-gold"
            />
          </label>
          <PasswordField
            label="Password"
            value={password}
            onChange={setPassword}
            autoComplete="new-password"
            placeholder="Create a password"
          />
          <PasswordField
            label="Confirm password"
            value={confirmPassword}
            onChange={setConfirmPassword}
            autoComplete="new-password"
            placeholder="Re-enter your password"
          />
          <button type="submit" disabled={busy} className="btn-primary w-full disabled:opacity-60">
            {busy ? 'Creating…' : 'Create account'}
          </button>
          <p className="text-center text-xs text-secondary">
            New accounts stay pending until an Administrator approves them.
          </p>
        </form>
      )}
    </Modal>
  )
}

export default AuthModal
