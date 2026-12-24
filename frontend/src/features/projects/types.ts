// src/features/projects/types.ts

export type ProjectStatus =
  | 'draft'
  | 'planning'
  | 'in_progress'
  | 'on_hold'
  | 'review'
  | 'completed'
  | 'cancelled'
  | 'archived'

export type ProjectPriority = 'low' | 'medium' | 'high' | 'urgent'

export interface ProjectMember {
  id: string
  user: string
  user_email: string
  user_full_name: string
  project_role: string
  joined_at: string
  left_at: string | null
}

export interface Milestone {
  id: string
  title: string
  description: string
  due_date: string | null
  status: 'pending' | 'in_progress' | 'completed' | 'cancelled'
  position: number
  created_at: string
  updated_at: string
}

export interface ProjectSummary {
  id: string
  client: string
  client_name: string
  name: string
  summary: string
  status: ProjectStatus
  priority: ProjectPriority
  start_date: string | null
  target_end_date: string | null
  project_lead: string | null
  project_lead_email: string | null
  created_by_email: string | null
  created_at: string
  updated_at: string
}

export interface ProjectDetail extends ProjectSummary {
  description: string
  actual_start_at: string | null
  completed_at: string | null
  source_submission: string | null
  members: ProjectMember[]
  milestones: Milestone[]
}

export interface ProjectPayload {
  client: string
  name: string
  summary?: string
  description?: string
  status?: ProjectStatus
  priority?: ProjectPriority
  start_date?: string | null
  target_end_date?: string | null
  project_lead?: string | null
}

export interface MilestonePayload {
  title: string
  description?: string
  due_date?: string | null
  status?: Milestone['status']
  position?: number
}

export type { Paginated } from '../../lib/types'
