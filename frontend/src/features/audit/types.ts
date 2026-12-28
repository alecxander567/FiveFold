// src/features/audit/types.ts

export interface AuditEvent {
  id: string
  actor: string | null
  actor_email: string | null
  action: string
  target_type: string
  target_id: string
  before_json: unknown
  after_json: unknown
  request_id: string
  ip_address: string | null
  created_at: string
}

export interface AuditEventFilters {
  action?: string
  target_type?: string
  search?: string
  ordering?: string
  page?: number
}
