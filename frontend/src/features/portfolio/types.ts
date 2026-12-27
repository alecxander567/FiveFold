// src/features/portfolio/types.ts

export type ShowcaseStatus =
  | 'draft'
  | 'pending_review'
  | 'approved'
  | 'rejected'
  | 'published'
  | 'unpublished'

export interface ProjectShowcase {
  id: string
  project: string
  project_name: string
  public_title: string
  public_summary: string
  challenge: string
  solution: string
  technology_tags: string[]
  cover_image_key: string
  public_url: string
  status: ShowcaseStatus
  client_identifying_content: boolean
  client_consent_recorded: boolean
  client_consent_reference: string
  client_consent_recorded_by: string | null
  client_consent_recorded_by_email: string | null
  client_consent_recorded_at: string | null
  submitted_by: string | null
  submitted_by_email: string | null
  submitted_at: string | null
  reviewed_by: string | null
  reviewed_by_email: string | null
  reviewed_at: string | null
  review_notes: string
  published_at: string | null
  created_at: string
  updated_at: string
}

export interface MemberShowcase {
  id: string
  user: string
  user_email: string
  public_name: string
  public_title: string
  public_bio: string
  skills: string[]
  portfolio_url: string
  status: ShowcaseStatus
  submitted_by: string | null
  submitted_by_email: string | null
  submitted_at: string | null
  reviewed_by: string | null
  reviewed_by_email: string | null
  reviewed_at: string | null
  review_notes: string
  published_at: string | null
  created_at: string
  updated_at: string
}

export interface ProjectShowcasePayload {
  project?: string
  public_title?: string
  public_summary?: string
  challenge?: string
  solution?: string
  technology_tags?: string[]
  cover_image_key?: string
  public_url?: string
}

export interface MemberShowcasePayload {
  user?: string
  public_name?: string
  public_title?: string
  public_bio?: string
  skills?: string[]
  portfolio_url?: string
}

export interface ClientConsentPayload {
  client_identifying_content?: boolean
  client_consent_recorded?: boolean
  client_consent_reference?: string
}

export type { Paginated } from '../../lib/types'
