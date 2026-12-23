// src/features/clients/types.ts

export type ClientType = 'individual' | 'business'
export type ClientServiceType =
  | 'website'
  | 'mobile_app'
  | 'software'
  | 'ui_ux'
  | 'automation'
  | 'it_consulting'
  | 'other'
export type ClientStatus = 'prospect' | 'active' | 'inactive' | 'archived'

export interface ClientContact {
  id: string
  name: string
  role: string
  email: string
  phone: string
  is_primary: boolean
  created_at?: string
  updated_at?: string
}

export interface ClientSummary {
  id: string
  client_type: ClientType
  name: string
  organization_name: string
  primary_email: string
  primary_phone: string
  industry: string
  service_type: ClientServiceType
  status: ClientStatus
  contact_count: number
  created_by_email: string | null
  created_at: string
  updated_at: string
}

export interface ClientDetail extends ClientSummary {
  website: string
  contacts: ClientContact[]
}

export interface ClientNote {
  id: string
  body: string
  visibility: string
  author_email: string | null
  created_at: string
  updated_at: string
}

export interface ClientActivity {
  id: string
  action: string
  summary: string
  metadata: Record<string, unknown>
  actor_email: string | null
  created_at: string
}

export type { Paginated } from '../../lib/types'

export interface ClientPayload {
  client_type?: ClientType
  name: string
  organization_name?: string
  primary_email?: string
  primary_phone?: string
  website?: string
  industry?: string
  service_type?: ClientServiceType
  status?: ClientStatus
  confirm_duplicate?: boolean
}

export interface ContactPayload {
  name: string
  role?: string
  email?: string
  phone?: string
  is_primary?: boolean
}
