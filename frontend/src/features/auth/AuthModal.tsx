// src/features/auth/AuthModal.tsx
// Authentication integration: sign in, create an account, or reset a password in a modal.

import { useState } from 'react'
import type { FormEvent } from 'react'
import { Eye, EyeOff } from 'lucide-react'

import Modal from '../../components/ui/Modal'
import { useAlert } from '../../components/ui/alert-context'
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

type Mode = 'login' | 'register' | 'forgot'
type ResetStep = 'request' | 'verify'

function AuthModal({ onClose, onAuthenticated }: AuthModalProps) {
  const { runWithLoading } = useLoading()
  const { showAlert } = useAlert()
  const [mode, setMode] = useState<Mode>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [resetStep, setResetStep] = useState<ResetStep>('request')
  const [resetCode, setResetCode] = useState('')
  const [busy, setBusy] = useState(false)

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    try {
      onAuthenticated(
        await runWithLoading(() => authApi.login(email, password), 'Signing you in…'),
      )
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not sign in',
        message: err instanceof Error ? err.message : 'Could not sign in.',
      })
    } finally {
      setBusy(false)
    }
  }

  async function handleRegister(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (password !== confirmPassword) {
      showAlert({
        tone: 'error',
        title: 'Passwords do not match',
        message: 'Enter the same password in both password fields.',
      })
      return
    }
    setBusy(true)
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
      setMode('login')
      setPassword('')
      setConfirmPassword('')
      showAlert({
        tone: 'success',
        title: 'Account created',
        message: 'An Administrator must approve your account before you can use the workspace.',
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not create account',
        message: err instanceof Error ? err.message : 'Could not create the account.',
      })
    } finally {
      setBusy(false)
    }
  }

  async function handleRequestCode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    try {
      const response = await runWithLoading(
        () => authApi.requestPasswordReset(email),
        'Sending reset code…',
      )
      setResetCode('')
      setPassword('')
      setConfirmPassword('')
      setResetStep('verify')
      showAlert({ tone: 'success', title: 'Reset code sent', message: response.message })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not send reset code',
        message: err instanceof Error ? err.message : 'Could not send the reset code.',
      })
    } finally {
      setBusy(false)
    }
  }

  async function handleResetPassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (password !== confirmPassword) {
      showAlert({
        tone: 'error',
        title: 'Passwords do not match',
        message: 'Enter the same password in both password fields.',
      })
      return
    }
    setBusy(true)
    try {
      await runWithLoading(
        () =>
          authApi.confirmPasswordReset({
            email,
            code: resetCode,
            password,
            confirm_password: confirmPassword,
          }),
        'Resetting your password…',
      )
      setMode('login')
      setResetStep('request')
      setResetCode('')
      setPassword('')
      setConfirmPassword('')
      showAlert({
        tone: 'success',
        title: 'Password reset',
        message: 'Your password has been reset. Sign in with your new password.',
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not reset password',
        message: err instanceof Error ? err.message : 'Could not reset the password.',
      })
    } finally {
      setBusy(false)
    }
  }

  function switchMode(nextMode: Mode) {
    setMode(nextMode)
    setResetStep('request')
    setResetCode('')
    setPassword('')
    setConfirmPassword('')
  }

  const title =
    mode === 'login'
      ? 'Welcome back'
      : mode === 'register'
        ? 'Create an account'
        : 'Forgot password'

  return (
    <Modal title={title} eyebrow="Team workspace" onClose={onClose} size="sm">
      {mode === 'forgot' ? (
        <button
          type="button"
          onClick={() => switchMode('login')}
          className="text-xs font-semibold text-secondary underline underline-offset-4 hover:text-dark"
        >
          Back to sign in
        </button>
      ) : (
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
      )}

      {mode === 'login' && (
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
              onClick={() => switchMode('forgot')}
              className="text-xs font-semibold text-dark underline underline-offset-4 hover:text-gold"
            >
              Forgot password?
            </button>
          </div>
          <button type="submit" disabled={busy} className="btn-primary w-full disabled:opacity-60">
            {busy ? 'Signing in…' : 'Sign in'}
          </button>
        </form>
      )}

      {mode === 'register' && (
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

      {mode === 'forgot' && resetStep === 'request' && (
        <form onSubmit={handleRequestCode} className="mt-4 space-y-3">
          <p className="text-sm text-secondary">
            Enter your account email. We will send a 6-digit reset code to that email.
          </p>
          <label className="block text-sm font-semibold">
            Email
            <input
              type="email"
              required
              autoFocus
              autoComplete="email"
              placeholder="you@company.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="mt-1 w-full rounded-lg border border-border bg-white px-4 py-3 font-normal outline-none focus:border-gold"
            />
          </label>
          <button type="submit" disabled={busy} className="btn-primary w-full disabled:opacity-60">
            {busy ? 'Sending code…' : 'Send reset code'}
          </button>
        </form>
      )}

      {mode === 'forgot' && resetStep === 'verify' && (
        <form onSubmit={handleResetPassword} className="mt-4 space-y-3">
          <p className="text-sm text-secondary">
            Enter the 6-digit code sent to your account email and choose a new password.
          </p>
          <label className="block text-sm font-semibold">
            Email
            <input
              type="email"
              required
              autoComplete="email"
              placeholder="you@company.com"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              className="mt-1 w-full rounded-lg border border-border bg-white px-4 py-3 font-normal outline-none focus:border-gold"
            />
          </label>
          <label className="block text-sm font-semibold">
            Reset code
            <input
              inputMode="numeric"
              pattern="\d{6}"
              maxLength={6}
              required
              autoFocus
              autoComplete="one-time-code"
              placeholder="6-digit code"
              value={resetCode}
              onChange={(event) =>
                setResetCode(event.target.value.replace(/\D/g, '').slice(0, 6))
              }
              className="mt-1 w-full rounded-lg border border-border bg-white px-4 py-3 font-normal tracking-[0.3em] outline-none focus:border-gold"
            />
          </label>
          <PasswordField
            label="New password"
            value={password}
            onChange={setPassword}
            autoComplete="new-password"
            placeholder="Create a new password"
          />
          <PasswordField
            label="Confirm new password"
            value={confirmPassword}
            onChange={setConfirmPassword}
            autoComplete="new-password"
            placeholder="Re-enter your new password"
          />
          <button type="submit" disabled={busy} className="btn-primary w-full disabled:opacity-60">
            {busy ? 'Resetting…' : 'Reset password'}
          </button>
          <button
            type="button"
            onClick={() => switchMode('forgot')}
            className="w-full text-center text-xs font-semibold text-secondary underline underline-offset-4 hover:text-dark"
          >
            Send a new code
          </button>
        </form>
      )}
    </Modal>
  )
}

export default AuthModal
