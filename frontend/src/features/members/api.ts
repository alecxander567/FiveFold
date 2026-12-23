// src/features/members/api.ts

import { request, toQuery } from '../../lib/http'
import type { Paginated } from '../../lib/types'
import type { Invitation, JoinRequest, TeamMember } from './types'

export const membersApi = {
  list: (params: {
    approval_status?: string
    role?: string
    search?: string
    page?: number
  }) => request<Paginated<TeamMember>>(`/members/${toQuery(params)}`),

  approve: (id: string) => request<TeamMember>(`/members/${id}/approve/`, { method: 'POST' }),

  reject: (id: string, reviewNotes = '') =>
    request<TeamMember>(`/members/${id}/reject/`, {
      method: 'POST',
      body: JSON.stringify({ review_notes: reviewNotes }),
    }),

  suspend: (id: string) => request<TeamMember>(`/members/${id}/suspend/`, { method: 'POST' }),

  activate: (id: string) => request<TeamMember>(`/members/${id}/activate/`, { method: 'POST' }),

  changeRole: (id: string, role: 'co_admin') =>
    request<TeamMember>(`/members/${id}/role/`, {
      method: 'POST',
      body: JSON.stringify({ role }),
    }),

  listInvitations: (params: { status?: string; search?: string; page?: number }) =>
    request<Paginated<Invitation>>(`/members/invitations/${toQuery(params)}`),

  createInvitation: (email: string) =>
    request<Invitation>('/members/invitations/', {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),

  revokeInvitation: (id: string) =>
    request<Invitation>(`/members/invitations/${id}/revoke/`, { method: 'POST' }),

  listJoinRequests: (params: { status?: string; page?: number }) =>
    request<Paginated<JoinRequest>>(`/members/join-requests/${toQuery(params)}`),

  approveJoinRequest: (id: string, reviewNotes = '') =>
    request<JoinRequest>(`/members/join-requests/${id}/approve/`, {
      method: 'POST',
      body: JSON.stringify({ review_notes: reviewNotes }),
    }),

  rejectJoinRequest: (id: string, reviewNotes = '') =>
    request<JoinRequest>(`/members/join-requests/${id}/reject/`, {
      method: 'POST',
      body: JSON.stringify({ review_notes: reviewNotes }),
    }),

  withdrawJoinRequest: (id: string) =>
    request<JoinRequest>(`/members/join-requests/${id}/withdraw/`, { method: 'POST' }),
}
