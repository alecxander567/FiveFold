// src/features/finance/api.ts

import { request, toQuery } from '../../lib/http'
import type { Paginated } from '../../lib/types'
import type {
  Allocation,
  AllocationPayload,
  Budget,
  BudgetPayload,
  CategoryPayload,
  Expense,
  ExpenseCategory,
  ExpensePayload,
  FinanceSummary,
  Payment,
  PaymentPayload,
} from './types'

export const financeApi = {
  summary: (projectId: string) =>
    request<FinanceSummary>(`/finance/projects/${projectId}/summary/`),

  getBudget: (projectId: string) =>
    request<Budget>(`/finance/projects/${projectId}/budget/`),

  setBudget: (projectId: string, payload: BudgetPayload) =>
    request<Budget>(`/finance/projects/${projectId}/budget/`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),

  listCategories: (params: { is_active?: string } = {}) =>
    request<ExpenseCategory[]>(`/finance/expense-categories/${toQuery(params)}`),

  createCategory: (payload: CategoryPayload) =>
    request<ExpenseCategory>('/finance/expense-categories/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateCategory: (id: string, payload: Partial<CategoryPayload>) =>
    request<ExpenseCategory>(`/finance/expense-categories/${id}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  listExpenses: (params: {
    project?: string
    category?: string
    status?: string
    search?: string
    ordering?: string
    page?: number
  }) => request<Paginated<Expense>>(`/finance/expenses/${toQuery(params)}`),

  createExpense: (payload: ExpensePayload) =>
    request<Expense>('/finance/expenses/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateExpense: (id: string, payload: Partial<ExpensePayload>) =>
    request<Expense>(`/finance/expenses/${id}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  approveExpense: (id: string) =>
    request<Expense>(`/finance/expenses/${id}/approve/`, { method: 'POST' }),

  rejectExpense: (id: string, reason = '') =>
    request<Expense>(`/finance/expenses/${id}/reject/`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),

  voidExpense: (id: string, reason = '') =>
    request<Expense>(`/finance/expenses/${id}/void/`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),

  listPayments: (params: {
    project?: string
    client?: string
    status?: string
    search?: string
    ordering?: string
    page?: number
  }) => request<Paginated<Payment>>(`/finance/payments/${toQuery(params)}`),

  createPayment: (payload: PaymentPayload) =>
    request<Payment>('/finance/payments/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updatePayment: (id: string, payload: Partial<PaymentPayload>) =>
    request<Payment>(`/finance/payments/${id}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  changePaymentStatus: (id: string, status: string) =>
    request<Payment>(`/finance/payments/${id}/status/`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    }),

  listAllocations: (params: {
    project?: string
    user?: string
    status?: string
    search?: string
    ordering?: string
    page?: number
  }) => request<Paginated<Allocation>>(`/finance/allocations/${toQuery(params)}`),

  createAllocation: (payload: AllocationPayload) =>
    request<Allocation>('/finance/allocations/', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  updateAllocation: (id: string, payload: Partial<AllocationPayload>) =>
    request<Allocation>(`/finance/allocations/${id}/`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),

  approveAllocation: (
    id: string,
    options: { allow_over_allocation?: boolean; exception_reason?: string } = {},
  ) =>
    request<Allocation>(`/finance/allocations/${id}/approve/`, {
      method: 'POST',
      body: JSON.stringify(options),
    }),

  markAllocationPaid: (id: string) =>
    request<Allocation>(`/finance/allocations/${id}/mark-paid/`, { method: 'POST' }),

  cancelAllocation: (id: string, reason = '') =>
    request<Allocation>(`/finance/allocations/${id}/cancel/`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
}
