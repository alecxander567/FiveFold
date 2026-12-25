// src/features/tasks/types.ts

export type TaskStatus =
  | 'backlog'
  | 'todo'
  | 'in_progress'
  | 'blocked'
  | 'in_review'
  | 'done'
  | 'cancelled'

export type TaskPriority = 'low' | 'medium' | 'high' | 'urgent'

export type CompletionStatus = 'pending' | 'approved' | 'declined'

export interface TaskCompletion {
  id: string
  documentation: string
  status: CompletionStatus
  submitted_by: string | null
  submitted_by_email: string | null
  submitted_by_name: string | null
  reviewed_by: string | null
  reviewed_by_email: string | null
  reviewed_by_name: string | null
  reviewed_at: string | null
  review_notes: string
  created_at: string
  updated_at: string
}

export interface TaskComment {
  id: string
  author: string | null
  author_email: string | null
  author_name: string | null
  body: string
  created_at: string
  updated_at: string
}

export interface TaskSummary {
  id: string
  project: string
  project_name: string
  project_status: string
  title: string
  status: TaskStatus
  priority: TaskPriority
  assignee: string | null
  assignee_email: string | null
  assignee_name: string | null
  created_by_email: string | null
  created_by_name: string | null
  start_date: string | null
  due_date: string | null
  completed_at: string | null
  position: number
  created_at: string
  updated_at: string
}

export interface TaskDetail extends TaskSummary {
  description: string
  completions: TaskCompletion[]
  comments: TaskComment[]
}

export interface TaskCreatePayload {
  project: string
  title: string
  description?: string
  status?: 'backlog' | 'todo'
  priority?: TaskPriority
  assignee?: string | null
  start_date?: string | null
  due_date?: string | null
  position?: number
}

export interface TaskBulkItemPayload {
  title: string
  description?: string
  due_date?: string | null
}

export interface TaskBulkCreatePayload {
  project: string
  assignee: string
  status?: 'backlog' | 'todo'
  priority?: TaskPriority
  start_date?: string | null
  due_date?: string | null
  items: TaskBulkItemPayload[]
}

export interface TaskUpdatePayload {
  title?: string
  description?: string
  priority?: TaskPriority
  assignee?: string | null
  start_date?: string | null
  due_date?: string | null
  position?: number
}

export type { Paginated } from '../../lib/types'
