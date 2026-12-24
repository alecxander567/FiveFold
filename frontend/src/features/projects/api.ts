// src/features/projects/api.ts

import { request, toQuery } from '../../lib/http'
import type {
  Milestone,
  MilestonePayload,
  Paginated,
  ProjectDetail,
  ProjectPayload,
  ProjectSummary,
} from './types'

export const projectsApi = {
  list: (params: {
    status?: string
    priority?: string
    client?: string
    search?: string
    ordering?: string
    page?: number
  }) => request<Paginated<ProjectSummary>>(`/projects/${toQuery(params)}`),

  get: (id: string) => request<ProjectDetail>(`/projects/${id}/`),

  create: (payload: ProjectPayload) =>
    request<ProjectDetail>('/projects/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  update: (id: string, payload: Partial<ProjectPayload>) =>
    request<ProjectDetail>(`/projects/${id}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  changeStatus: (id: string, status: string) =>
    request<ProjectDetail>(`/projects/${id}/status/`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    }),

  archive: (id: string) => request<ProjectDetail>(`/projects/${id}/archive/`, { method: 'POST' }),

  restore: (id: string) => request<ProjectDetail>(`/projects/${id}/restore/`, { method: 'POST' }),

  addMilestone: (projectId: string, payload: MilestonePayload) =>
    request<Milestone>(`/projects/${projectId}/milestones/`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateMilestone: (projectId: string, milestoneId: string, payload: Partial<MilestonePayload>) =>
    request<Milestone>(`/projects/${projectId}/milestones/${milestoneId}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  deleteMilestone: (projectId: string, milestoneId: string) =>
    request<void>(`/projects/${projectId}/milestones/${milestoneId}/`, { method: 'DELETE' }),
}
