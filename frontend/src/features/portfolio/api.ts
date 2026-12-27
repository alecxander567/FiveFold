// src/features/portfolio/api.ts

import { request, toQuery } from '../../lib/http'
import type { Paginated } from '../../lib/types'
import type {
  ClientConsentPayload,
  MemberShowcase,
  MemberShowcasePayload,
  ProjectShowcase,
  ProjectShowcasePayload,
} from './types'

type ShowcaseListParams = {
  status?: string
  search?: string
  ordering?: string
  page?: number
}

export const portfolioApi = {
  listProjectShowcases: (params: ShowcaseListParams) =>
    request<Paginated<ProjectShowcase>>(`/portfolio/project-showcases/${toQuery(params)}`),

  createProjectShowcase: (payload: ProjectShowcasePayload) =>
    request<ProjectShowcase>('/portfolio/project-showcases/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateProjectShowcase: (id: string, payload: ProjectShowcasePayload) =>
    request<ProjectShowcase>(`/portfolio/project-showcases/${id}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  submitProjectShowcase: (id: string) =>
    request<ProjectShowcase>(`/portfolio/project-showcases/${id}/submit/`, { method: 'POST' }),

  approveProjectShowcase: (id: string) =>
    request<ProjectShowcase>(`/portfolio/project-showcases/${id}/approve/`, { method: 'POST' }),

  rejectProjectShowcase: (id: string, reviewNotes: string) =>
    request<ProjectShowcase>(`/portfolio/project-showcases/${id}/reject/`, {
      method: 'POST',
      body: JSON.stringify({ review_notes: reviewNotes }),
    }),

  publishProjectShowcase: (id: string) =>
    request<ProjectShowcase>(`/portfolio/project-showcases/${id}/publish/`, { method: 'POST' }),

  unpublishProjectShowcase: (id: string) =>
    request<ProjectShowcase>(`/portfolio/project-showcases/${id}/unpublish/`, { method: 'POST' }),

  recordProjectConsent: (id: string, payload: ClientConsentPayload) =>
    request<ProjectShowcase>(`/portfolio/project-showcases/${id}/client-consent/`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listMemberShowcases: (params: ShowcaseListParams) =>
    request<Paginated<MemberShowcase>>(`/portfolio/member-showcases/${toQuery(params)}`),

  createMemberShowcase: (payload: MemberShowcasePayload) =>
    request<MemberShowcase>('/portfolio/member-showcases/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateMemberShowcase: (id: string, payload: MemberShowcasePayload) =>
    request<MemberShowcase>(`/portfolio/member-showcases/${id}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  submitMemberShowcase: (id: string) =>
    request<MemberShowcase>(`/portfolio/member-showcases/${id}/submit/`, { method: 'POST' }),

  approveMemberShowcase: (id: string) =>
    request<MemberShowcase>(`/portfolio/member-showcases/${id}/approve/`, { method: 'POST' }),

  rejectMemberShowcase: (id: string, reviewNotes: string) =>
    request<MemberShowcase>(`/portfolio/member-showcases/${id}/reject/`, {
      method: 'POST',
      body: JSON.stringify({ review_notes: reviewNotes }),
    }),

  publishMemberShowcase: (id: string) =>
    request<MemberShowcase>(`/portfolio/member-showcases/${id}/publish/`, { method: 'POST' }),

  unpublishMemberShowcase: (id: string) =>
    request<MemberShowcase>(`/portfolio/member-showcases/${id}/unpublish/`, { method: 'POST' }),
}
