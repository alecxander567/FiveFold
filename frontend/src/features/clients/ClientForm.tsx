// src/features/clients/ClientForm.tsx

import { useState } from 'react'
import type { FormEvent } from 'react'

import { ApiError } from '../../lib/http'
import { useLoading } from '../../components/ui/loading-context'
import { serviceTypeOptions } from './labels'
import { clientsApi } from './api'
import type {
  ClientDetail,
  ClientServiceType,
  ClientStatus,
  ClientSummary,
  ClientType,
} from './types'

interface ClientFormProps {
  onCreated: (client: ClientDetail) => void
  onCancel?: () => void
}

const emptyForm = {
  name: '',
  organization_name: '',
  primary_email: '',
  primary_phone: '',
  industry: '',
  client_type: 'business' as ClientType,
  service_type: 'other' as ClientServiceType,
  status: 'prospect' as ClientStatus,
}

function ClientForm({ onCreated, onCancel }: ClientFormProps) {
  const { runWithLoading } = useLoading()
  const [form, setForm] = useState(emptyForm)
  const [duplicates, setDuplicates] = useState<ClientSummary[]>([])
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function update<K extends keyof typeof emptyForm>(field: K, value: (typeof emptyForm)[K]) {
    setForm((previous) => ({ ...previous, [field]: value }))
  }

  async function submit(confirmDuplicate: boolean) {
    setBusy(true)
    setError('')
    try {
      await runWithLoading(async () => {
        try {
          const created = await clientsApi.create({
            ...form,
            confirm_duplicate: confirmDuplicate,
          })
          setForm(emptyForm)
          setDuplicates([])
          onCreated(created)
        } catch (err) {
          if (err instanceof ApiError && err.status === 409 && !confirmDuplicate) {
            const found = await clientsApi.checkDuplicates(form.primary_email, form.primary_phone)
            setDuplicates(found.results)
            setError('A client with this email or phone already exists.')
          } else {
            setError(err instanceof Error ? err.message : 'Could not create client.')
          }
        }
      }, confirmDuplicate ? 'Saving client…' : 'Creating client…')
    } finally {
      setBusy(false)
    }
  }

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void submit(false)
  }

  const inputClass =
    'mt-1 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal normal-case tracking-normal outline-none focus:border-gold'

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <label className="text-xs font-bold uppercase tracking-wide">
          Name
          <input
            required
            value={form.name}
            onChange={(event) => update('name', event.target.value)}
            className={inputClass}
          />
        </label>

        <label className="text-xs font-bold uppercase tracking-wide">
          Organization
          <input
            value={form.organization_name}
            onChange={(event) => update('organization_name', event.target.value)}
            className={inputClass}
          />
        </label>

        <label className="text-xs font-bold uppercase tracking-wide">
          Email
          <input
            type="email"
            value={form.primary_email}
            onChange={(event) => update('primary_email', event.target.value)}
            className={inputClass}
          />
        </label>

        <label className="text-xs font-bold uppercase tracking-wide">
          Phone
          <input
            value={form.primary_phone}
            onChange={(event) => update('primary_phone', event.target.value)}
            className={inputClass}
          />
        </label>

        <label className="text-xs font-bold uppercase tracking-wide">
          Type
          <select
            value={form.client_type}
            onChange={(event) => update('client_type', event.target.value as ClientType)}
            className={inputClass}
          >
            <option value="business">Business</option>
            <option value="individual">Individual</option>
          </select>
        </label>

        <label className="text-xs font-bold uppercase tracking-wide">
          Service
          <select
            value={form.service_type}
            onChange={(event) => update('service_type', event.target.value as ClientServiceType)}
            className={inputClass}
          >
            {serviceTypeOptions.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </select>
        </label>

      </div>

      {error && <p className="mt-3 rounded-lg bg-amber-50 p-3 text-sm text-amber-800">{error}</p>}

      {duplicates.length > 0 && (
        <div className="mt-3 rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm">
          <p className="font-semibold">Possible duplicates</p>
          <ul className="mt-1 space-y-1">
            {duplicates.map((duplicate) => (
              <li key={duplicate.id}>
                {duplicate.organization_name || duplicate.name}
                {duplicate.primary_email ? ` · ${duplicate.primary_email}` : ''}
              </li>
            ))}
          </ul>
          <button
            type="button"
            disabled={busy}
            onClick={() => void submit(true)}
            className="mt-2 rounded-lg bg-amber-700 px-3 py-2 text-xs font-bold text-white disabled:opacity-60"
          >
            Create anyway
          </button>
        </div>
      )}

      <div className="flex items-center gap-3">
        <button type="submit" disabled={busy} className="btn-primary disabled:opacity-60">
          {busy ? 'Saving…' : 'Create client'}
        </button>
        {onCancel && (
          <button
            type="button"
            onClick={onCancel}
            disabled={busy}
            className="btn-secondary disabled:opacity-60"
          >
            Cancel
          </button>
        )}
      </div>
    </form>
  )
}

export default ClientForm
