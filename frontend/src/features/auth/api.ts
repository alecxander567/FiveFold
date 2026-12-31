// src/features/auth/api.ts

import { request } from '../../lib/http'
import type {
  CurrentUser,
  MessageResponse,
  PasswordResetConfirmPayload,
  RegisterPayload,
} from './types'

export const authApi = {
  // The backend answers 204 with no body when no one is signed in.
  getCurrentUser: async (): Promise<CurrentUser | null> =>
    (await request<CurrentUser | undefined>('/auth/me/')) ?? null,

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
