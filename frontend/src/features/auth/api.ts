// src/features/auth/api.ts

import { request } from '../../lib/http'
import type {
  CurrentUser,
  MessageResponse,
  PasswordResetConfirmPayload,
  RegisterPayload,
} from './types'

export const authApi = {
  getCurrentUser: () => request<CurrentUser>('/auth/me/'),

  login: (email: string, password: string) =>
    request<CurrentUser>('/auth/login/', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  register: (payload: RegisterPayload) =>
    request<CurrentUser>('/auth/register/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  requestPasswordReset: (email: string) =>
    request<MessageResponse>('/auth/password-reset/', {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),

  confirmPasswordReset: (payload: PasswordResetConfirmPayload) =>
    request<MessageResponse>('/auth/password-reset/confirm/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  logout: () => request<void>('/auth/logout/', { method: 'POST' }),
}
