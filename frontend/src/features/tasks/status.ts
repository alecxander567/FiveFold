import type { TaskStatus } from './types'

// In Review and Done are set by the completion workflow, not by status buttons.
export const statusTransitions: Record<TaskStatus, TaskStatus[]> = {
  backlog: ['todo', 'cancelled'],
  todo: ['in_progress', 'cancelled'],
  in_progress: ['blocked', 'cancelled'],
  blocked: ['in_progress', 'cancelled'],
  in_review: [],
  done: [],
  cancelled: [],
}

export const submittableStatuses: TaskStatus[] = ['backlog', 'todo', 'in_progress', 'blocked']
