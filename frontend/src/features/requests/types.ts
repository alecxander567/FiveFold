// src/features/requests/types.ts

export type QuestionType =
  | 'short_text'
  | 'long_text'
  | 'single_choice'
  | 'multiple_choice'
  | 'yes_no'

export interface QuestionOption {
  value: string
  label: string
  description?: string
}

export interface PublicQuestion {
  key: string
  label: string
  help_text: string
  question_type: QuestionType
  is_required: boolean
  position: number
  options: QuestionOption[]
  validation: {
    max_length?: number
    format?: string
  }
}

export interface PublicForm {
  title: string
  description: string
  questions: PublicQuestion[]
}

export interface PublicLinkForm extends PublicForm {
  expires_at: string
  prepared_for: string
}

export interface PublicSubmissionPayload {
  submitted_name: string
  submitted_email: string
  submitted_phone?: string
  answers: Record<string, unknown>
}

export interface PublicSubmissionResponse {
  status: string
  message: string
}

export type SubmissionStatus =
  | 'new'
  | 'reviewing'
  | 'needs_clarification'
  | 'accepted'
  | 'declined'
  | 'converted'

export interface SubmissionAnswer {
  id: string
  question_key: string
  question_label: string
  question_type: QuestionType | null
  answer: unknown
}

export interface SubmissionSummary {
  id: string
  submitted_name: string
  submitted_email: string
  submitted_phone: string
  status: SubmissionStatus
  source: 'website' | 'form_link'
  template_name: string
  version_number: number
  client: string | null
  client_name: string | null
  converted_project: string | null
  reviewed_by_email: string | null
  reviewed_at: string | null
  review_notes: string
  submitted_at: string
  created_at: string
}

export interface SubmissionDetail extends SubmissionSummary {
  answers: SubmissionAnswer[]
}

export interface FormLink {
  id: string
  client: string | null
  client_name: string | null
  template: string
  template_name: string
  template_version: string
  version_number: number
  status: string
  expires_at: string
  revoked_at: string | null
  max_submissions: number | null
  submission_count: number
  created_by_email: string | null
  created_at: string
  updated_at: string
}

export interface FormLinkCreated extends FormLink {
  token: string
  url: string
}

export interface QuestionOutput extends QuestionOption {
  id: string
  key: string
  label: string
  help_text: string
  question_type: QuestionType
  is_required: boolean
  position: number
  options: QuestionOption[]
  validation: Record<string, unknown>
}

export interface RequestTemplateVersion {
  id: string
  version_number: number
  published_at: string
  created_at: string
  created_by_email: string | null
  questions: QuestionOutput[]
}

export interface RequestTemplateSummary {
  id: string
  name: string
  description: string
  is_active: boolean
  is_default: boolean
  created_by_email: string | null
  latest_version_number: number | null
  versions_count: number
  created_at: string
  updated_at: string
}

export interface RequestTemplateDetail extends RequestTemplateSummary {
  versions: RequestTemplateVersion[]
}

export interface NotificationItem {
  id: string
  event_type: string
  title: string
  body: string
  target_type: string
  target_id: string
  read_at: string | null
  created_at: string
}

export interface NotificationPreference {
  event_type: string
  in_app_enabled: boolean
  email_enabled: boolean
}

export interface LinkCreatePayload {
  client?: string | null
  template?: string
  template_version?: string
  expires_in_days?: number
  max_submissions?: number | null
}

export type { Paginated } from '../../lib/types'
