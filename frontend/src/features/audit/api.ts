// src/features/audit/api.ts

import { request, toQuery } from '../../lib/http'
import type { Paginated } from '../../lib/types'
import type { AuditEvent, AuditEventFilters } from './types'

export const auditApi = {
  list: (params: AuditEventFilters = {}) =>
    request<Paginated<AuditEvent>>(`/audit/events/${toQuery({ ...params })}`),

  get: (id: string) => request<AuditEvent>(`/audit/events/${id}/`),
}
