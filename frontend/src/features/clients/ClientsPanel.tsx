// src/features/clients/ClientsPanel.tsx
// Client management integration: a table of clients with modal add/detail forms.

import { useEffect, useState } from 'react'

import Modal from '../../components/ui/Modal'
import ClientDetail from './ClientDetail'
import ClientForm from './ClientForm'
import { serviceTypeLabels, serviceTypeOptions } from './labels'
import { clientsApi } from './api'
import type { ClientDetail as ClientDetailData, ClientSummary } from './types'
import type { CurrentUser } from '../auth/types'

interface ClientsPanelProps {
  user: CurrentUser
}

const statusClasses: Record<string, string> = {
  prospect: 'bg-amber-100 text-amber-800',
  active: 'bg-emerald-100 text-emerald-800',
  inactive: 'bg-stone-200 text-stone-700',
  archived: 'bg-stone-300 text-stone-700',
}

function ClientsPanel({ user }: ClientsPanelProps) {
  const [clients, setClients] = useState<ClientSummary[]>([])
  const [total, setTotal] = useState(0)
  const [hasNext, setHasNext] = useState(false)
  const [hasPrevious, setHasPrevious] = useState(false)
  const [page, setPage] = useState(1)
  const [searchInput, setSearchInput] = useState('')
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [serviceFilter, setServiceFilter] = useState('')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const [selected, setSelected] = useState<ClientDetailData | null>(null)
  const [formOpen, setFormOpen] = useState(false)
  const [error, setError] = useState('')
  const [reloadToken, setReloadToken] = useState(0)

  const canManage = user.role === 'admin' || user.role === 'co_admin'

  useEffect(() => {
    let active = true
    clientsApi
      .list({ search, status: statusFilter, service_type: serviceFilter, page })
      .then((result) => {
        if (!active) return
        setClients(result.results)
        setTotal(result.count)
        setHasNext(Boolean(result.next))
        setHasPrevious(Boolean(result.previous))
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load clients.')
      })
    return () => {
      active = false
    }
  }, [search, statusFilter, serviceFilter, page, reloadToken])

  useEffect(() => {
    if (!selectedId) return
    let active = true
    clientsApi
      .get(selectedId)
      .then((client) => {
        if (!active) return
        setSelected(client)
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load the client.')
        setSelected(null)
      })
    return () => {
      active = false
    }
  }, [selectedId, reloadToken])

  function reload() {
    setReloadToken((token) => token + 1)
  }

  function closeDetail() {
    setSelectedId(null)
    setSelected(null)
  }

  function handleCreated() {
    setFormOpen(false)
    reload()
  }

  function handleArchived() {
    closeDetail()
    reload()
  }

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
            placeholder="Search clients…"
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
          <option value="prospect">Prospect</option>
          <option value="active">Active</option>
          <option value="inactive">Inactive</option>
          <option value="archived">Archived</option>
        </select>

        <select
          value={serviceFilter}
          onChange={(event) => {
            setPage(1)
            setServiceFilter(event.target.value)
          }}
          className="rounded-lg border border-border bg-white px-3 py-2 text-sm"
        >
          <option value="">All services</option>
          {serviceTypeOptions.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>

        <span className="text-xs font-bold text-secondary">{total} client(s)</span>

        {canManage && (
          <button
            type="button"
            onClick={() => setFormOpen(true)}
            className="btn-primary ml-auto px-4 py-2 text-xs"
          >
            + New client
          </button>
        )}
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      <div className="overflow-hidden rounded-2xl border border-border bg-light">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[900px] text-left text-sm">
            <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
              <tr>
                <th className="px-4 py-3">Client</th>
                <th className="px-4 py-3">Contact</th>
                <th className="px-4 py-3">Type</th>
                <th className="px-4 py-3">Service</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Contacts</th>
                <th className="px-4 py-3">Created</th>
                <th className="px-4 py-3" />
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {clients.map((client) => (
                <tr
                  key={client.id}
                  onClick={() => setSelectedId(client.id)}
                  className="cursor-pointer transition-colors hover:bg-cream/60"
                >
                  <td className="px-4 py-3">
                    <p className="font-semibold">{client.organization_name || client.name}</p>
                    {client.organization_name && client.name !== client.organization_name && (
                      <p className="text-xs text-secondary">{client.name}</p>
                    )}
                  </td>
                  <td className="px-4 py-3">
                    <p>{client.primary_email || '—'}</p>
                    <p className="text-xs text-secondary">{client.primary_phone || 'No phone'}</p>
                  </td>
                  <td className="px-4 py-3 capitalize">{client.client_type}</td>
                  <td className="px-4 py-3">{serviceTypeLabels[client.service_type]}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${
                        statusClasses[client.status] ?? 'bg-cream text-dark'
                      }`}
                    >
                      {client.status}
                    </span>
                  </td>
                  <td className="px-4 py-3">{client.contact_count}</td>
                  <td className="px-4 py-3 text-xs text-secondary">
                    {new Date(client.created_at).toLocaleDateString()}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <button
                      type="button"
                      onClick={(event) => {
                        event.stopPropagation()
                        setSelectedId(client.id)
                      }}
                      className="rounded-lg border border-border bg-white px-3 py-1.5 text-xs font-bold transition-colors hover:border-gold hover:text-gold"
                    >
                      Open
                    </button>
                  </td>
                </tr>
              ))}

              {clients.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-4 py-10 text-center text-sm text-secondary">
                    No clients found.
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

      {formOpen && (
        <Modal
          title="New client"
          eyebrow="Client management"
          onClose={() => setFormOpen(false)}
          size="lg"
        >
          <ClientForm onCreated={handleCreated} onCancel={() => setFormOpen(false)} />
        </Modal>
      )}

      {selectedId && (
        <Modal
          title="Client record"
          eyebrow="Client management"
          onClose={closeDetail}
          size="lg"
        >
          {selected ? (
            <ClientDetail
              key={selected.id}
              client={selected}
              canManage={canManage}
              onChanged={reload}
              onArchived={handleArchived}
            />
          ) : (
            <p className="text-sm text-secondary">Loading client…</p>
          )}
        </Modal>
      )}
    </div>
  )
}

export default ClientsPanel
