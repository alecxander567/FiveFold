// src/features/requests/api.ts

import { request, toQuery } from '../../lib/http'
import type { ProjectDetail } from '../projects/types'
import type {
  FormLink,
  FormLinkCreated,
  LinkCreatePayload,
  NotificationItem,
  NotificationPreference,
  Paginated,
  PublicForm,
  PublicLinkForm,
  PublicSubmissionPayload,
  PublicSubmissionResponse,
  RequestTemplateDetail,
  RequestTemplateSummary,
  SubmissionDetail,
  SubmissionSummary,
} from './types'

export const publicFormsApi = {
  getSiteForm: () => request<PublicForm>('/public/request-forms/site/'),

  submitSiteForm: (payload: PublicSubmissionPayload) =>
    request<PublicSubmissionResponse>('/public/request-forms/site/submit/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  getLinkForm: (token: string) =>
    request<PublicLinkForm>(`/public/request-forms/${encodeURIComponent(token)}/`),

  submitLinkForm: (token: string, payload: PublicSubmissionPayload) =>
    request<PublicSubmissionResponse>(
      `/public/request-forms/${encodeURIComponent(token)}/submit/`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      },
    ),
}

export const requestsApi = {
  listSubmissions: (params: {
    status?: string
    source?: string
    search?: string
    ordering?: string
    page?: number
  }) => request<Paginated<SubmissionSummary>>(`/client-requests/submissions/${toQuery(params)}`),

  getSubmission: (id: string) =>
    request<SubmissionDetail>(`/client-requests/submissions/${id}/`),

  getUnseenSubmissions: () =>
    request<{ count: number }>('/client-requests/submissions/unseen/'),

  markSubmissionsSeen: () =>
    request<{ updated: number }>('/client-requests/submissions/mark-seen/', {
      method: 'POST',
    }),

  startReview: (id: string) =>
    request<SubmissionDetail>(`/client-requests/submissions/${id}/reviewing/`, {
      method: 'POST',
    }),

  clarify: (id: string, reviewNotes: string) =>
    request<SubmissionDetail>(`/client-requests/submissions/${id}/clarify/`, {
      method: 'POST',
      body: JSON.stringify({ review_notes: reviewNotes }),
    }),

  decline: (id: string, reviewNotes: string) =>
    request<SubmissionDetail>(`/client-requests/submissions/${id}/decline/`, {
      method: 'POST',
      body: JSON.stringify({ review_notes: reviewNotes }),
    }),

  accept: (
    id: string,
    payload: { client_id?: string | null; confirm_duplicate?: boolean; review_notes?: string },
  ) =>
    request<SubmissionDetail>(`/client-requests/submissions/${id}/accept/`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  convert: (
    id: string,
    payload: {
      name?: string
      summary?: string
      description?: string
      priority?: string
      start_date?: string | null
      target_end_date?: string | null
      project_lead?: string | null
    },
  ) =>
    request<ProjectDetail>(`/client-requests/submissions/${id}/convert/`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listLinks: (params: { status?: string; search?: string; page?: number }) =>
    request<Paginated<FormLink>>(`/client-request-links/${toQuery(params)}`),

  createLink: (payload: LinkCreatePayload) =>
    request<FormLinkCreated>('/client-request-links/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  revokeLink: (id: string) =>
    request<FormLink>(`/client-request-links/${id}/revoke/`, { method: 'POST' }),

  listTemplates: () => request<Paginated<RequestTemplateSummary>>('/client-request-templates/'),

  getTemplate: (id: string) =>
    request<RequestTemplateDetail>(`/client-request-templates/${id}/`),
}

export const notificationsApi = {
  list: (params: { unread?: boolean; page?: number } = {}) => {
    const query = toQuery({
      unread: params.unread ? 'true' : undefined,
      page: params.page,
    })
    return request<Paginated<NotificationItem>>(`/notifications/${query}`)
  },

  markRead: (id: string) =>
    request<NotificationItem>(`/notifications/${id}/read/`, { method: 'POST' }),

  markAllRead: () =>
    request<{ updated: number; read_at: string }>('/notifications/read-all/', {
      method: 'POST',
    }),

  listPreferences: () =>
    request<NotificationPreference[]>('/notifications/preferences/'),

  updatePreference: (
    eventType: string,
    payload: { in_app_enabled?: boolean; email_enabled?: boolean },
  ) =>
    request<NotificationPreference>(
      `/notifications/preferences/${encodeURIComponent(eventType)}/`,
      {
        method: 'PATCH',
        body: JSON.stringify(payload),
      },
    ),
}
