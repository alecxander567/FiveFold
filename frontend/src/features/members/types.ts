// src/features/members/types.ts

import type { Role } from '../auth/types'

export interface TeamMemberProfile {
  id: string
  display_name: string
  job_title: string
  bio: string
  approval_status: 'pending' | 'approved' | 'rejected' | 'suspended'
  availability_status: string
  joined_on: string | null
  created_at: string
  updated_at: string
}

export interface TeamMember {
  id: string
  email: string
  first_name: string
  last_name: string
  full_name: string
  role: Role
  date_joined: string
  profile: TeamMemberProfile | null
}

export interface Invitation {
  id: string
  email: string
  status: 'pending' | 'accepted' | 'expired' | 'revoked'
  expires_at: string
  accepted_by: string | null
  accepted_at: string | null
  revoked_at: string | null
  created_at: string
  updated_at: string
  invited_by: string
  invited_by_email: string
  token?: string
}

export interface MemberBrief {
  id: string
  email: string
  full_name: string
  role: Role
}

export interface JoinRequest {
  id: string
  user: MemberBrief
  message: string
  portfolio_url: string
  portfolio_file_key: string
  resume_file_key: string
  status: 'pending' | 'approved' | 'rejected' | 'withdrawn'
  reviewed_by: MemberBrief | null
  reviewed_at: string | null
  review_notes: string
  created_at: string
  updated_at: string
}
