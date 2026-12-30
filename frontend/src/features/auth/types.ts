// src/features/auth/types.ts

export type Role = 'admin' | 'co_admin' | 'member'

export interface MemberProfile {
  id: string
  display_name: string
  phone: string
  bio: string
  job_title: string
  approval_status: string
  availability_status: string
}

export interface CurrentUser {
  id: string
  email: string
  first_name: string
  last_name: string
  full_name: string
  role: Role
  is_active: boolean
  profile: MemberProfile | null
}

export interface RegisterPayload {
  email: string
  password: string
  first_name?: string
  last_name?: string
  display_name?: string
}

export interface MessageResponse {
  message: string
}

export interface PasswordResetConfirmPayload {
  email: string
  code: string
  password: string
  confirm_password: string
}
