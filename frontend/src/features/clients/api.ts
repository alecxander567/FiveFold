// src/features/clients/api.ts

import { request, toQuery } from '../../lib/http'
import type {
  ClientActivity,
  ClientContact,
  ClientDetail,
  ClientNote,
  ClientPayload,
  ClientSummary,
  ContactPayload,
  Paginated,
} from './types'

export const clientsApi = {
  list: (params: {
    search?: string
    status?: string
    client_type?: string
    service_type?: string
    ordering?: string
    page?: number
  }) => request<Paginated<ClientSummary>>(`/clients/${toQuery(params)}`),

  get: (id: string) => request<ClientDetail>(`/clients/${id}/`),

  create: (payload: ClientPayload) =>
    request<ClientDetail>('/clients/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  update: (id: string, payload: Partial<ClientPayload>) =>
    request<ClientDetail>(`/clients/${id}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  archive: (id: string) => request<void>(`/clients/${id}/`, { method: 'DELETE' }),

  checkDuplicates: (email: string, phone: string) =>
    request<{ count: number; results: ClientSummary[] }>(
      `/clients/check-duplicate/${toQuery({ email, phone })}`,
    ),

  listContacts: (clientId: string) =>
    request<ClientContact[]>(`/clients/${clientId}/contacts/`),

  createContact: (clientId: string, payload: ContactPayload) =>
    request<ClientContact>(`/clients/${clientId}/contacts/`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteContact: (clientId: string, contactId: string) =>
    request<void>(`/clients/${clientId}/contacts/${contactId}/`, { method: 'DELETE' }),

  listNotes: (clientId: string) => request<ClientNote[]>(`/clients/${clientId}/notes/`),

  createNote: (clientId: string, body: string) =>
    request<ClientNote>(`/clients/${clientId}/notes/`, {
      method: 'POST',
      body: JSON.stringify({ body }),
    }),

  deleteNote: (clientId: string, noteId: string) =>
    request<void>(`/clients/${clientId}/notes/${noteId}/`, { method: 'DELETE' }),

  listActivity: (clientId: string) =>
    request<Paginated<ClientActivity>>(`/clients/${clientId}/activity/`),
}
