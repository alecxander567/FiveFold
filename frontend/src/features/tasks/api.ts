// src/features/tasks/api.ts

import { request, toQuery } from '../../lib/http'
import type { Paginated } from '../../lib/types'
import type {
  TaskBulkCreatePayload,
  TaskComment,
  TaskCompletion,
  TaskCreatePayload,
  TaskDetail,
  TaskSummary,
  TaskUpdatePayload,
} from './types'

export const tasksApi = {
  list: (params: {
    project?: string
    status?: string
    priority?: string
    assignee?: string
    search?: string
    ordering?: string
    page?: number
  }) => request<Paginated<TaskSummary>>(`/tasks/${toQuery(params)}`),

  get: (id: string) => request<TaskDetail>(`/tasks/${id}/`),

  getUnseenCount: () => request<{ count: number }>('/tasks/unseen/'),

  markSeen: () => request<{ updated: number }>('/tasks/mark-seen/', { method: 'POST' }),

  create: (payload: TaskCreatePayload) =>
    request<TaskDetail>('/tasks/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  createList: (payload: TaskBulkCreatePayload) =>
    request<TaskDetail[]>('/tasks/bulk/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  update: (id: string, payload: TaskUpdatePayload) =>
    request<TaskDetail>(`/tasks/${id}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  remove: (id: string) => request<void>(`/tasks/${id}/`, { method: 'DELETE' }),

  changeStatus: (id: string, status: string) =>
    request<TaskDetail>(`/tasks/${id}/status/`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    }),

  assign: (id: string, userId: string) =>
    request<TaskDetail>(`/tasks/${id}/assign/`, {
      method: 'POST',
      body: JSON.stringify({ user: userId }),
    }),

  listCompletions: (id: string) =>
    request<TaskCompletion[]>(`/tasks/${id}/completions/`),

  submitCompletion: (id: string, documentation: string) =>
    request<TaskDetail>(`/tasks/${id}/completions/`, {
      method: 'POST',
      body: JSON.stringify({ documentation }),
    }),

  approveCompletion: (id: string, completionId: string) =>
    request<TaskDetail>(`/tasks/${id}/completions/${completionId}/approve/`, {
      method: 'POST',
    }),

  declineCompletion: (id: string, completionId: string, reviewNotes: string) =>
    request<TaskDetail>(`/tasks/${id}/completions/${completionId}/decline/`, {
      method: 'POST',
      body: JSON.stringify({ review_notes: reviewNotes }),
    }),

  listComments: (id: string) => request<TaskComment[]>(`/tasks/${id}/comments/`),

  addComment: (id: string, body: string) =>
    request<TaskComment>(`/tasks/${id}/comments/`, {
      method: 'POST',
      body: JSON.stringify({ body }),
    }),
}
