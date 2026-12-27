// src/features/finance/types.ts

export type ExpenseStatus = 'draft' | 'approved' | 'rejected' | 'voided'
export type PaymentStatus = 'pending' | 'received' | 'failed' | 'refunded' | 'voided'
export type AllocationBasis = 'fixed' | 'percentage'
export type AllocationStatus = 'proposed' | 'approved' | 'paid' | 'cancelled'

export interface BudgetRevision {
  id: string
  revision_number: number
  previous_amount: string | null
  new_amount: string
  currency: string
  notes: string
  created_by: string | null
  created_by_email: string | null
  created_at: string
}

export interface Budget {
  id: string
  project: string
  project_name: string
  approved_amount: string
  currency: string
  notes: string
  approved_by: string | null
  approved_by_email: string | null
  approved_at: string | null
  created_at: string
  updated_at: string
  revisions: BudgetRevision[]
}

export interface ExpenseCategory {
  id: string
  name: string
  code: string
  is_active: boolean
  is_recurring: boolean
  created_at: string
  updated_at: string
}

export interface Expense {
  id: string
  project: string | null
  project_name: string | null
  category: string
  category_name: string
  description: string
  amount: string
  currency: string
  incurred_on: string
  vendor: string
  reference: string
  status: ExpenseStatus
  recorded_by: string | null
  recorded_by_email: string | null
  reviewed_by: string | null
  reviewed_by_email: string | null
  reviewed_at: string | null
  created_at: string
  updated_at: string
}

export interface Payment {
  id: string
  project: string
  project_name: string
  client: string
  client_name: string
  amount: string
  currency: string
  received_on: string | null
  method: string
  reference: string
  status: PaymentStatus
  recorded_by: string | null
  recorded_by_email: string | null
  created_at: string
  updated_at: string
}

export interface Allocation {
  id: string
  project: string
  project_name: string
  user: string
  user_email: string
  user_name: string | null
  basis: AllocationBasis
  basis_value: string
  allocated_amount: string
  currency: string
  description: string
  status: AllocationStatus
  approved_by: string | null
  approved_by_email: string | null
  approved_at: string | null
  exception_approved: boolean
  exception_reason: string
  exception_approved_by: string | null
  exception_approved_by_email: string | null
  exception_approved_at: string | null
  created_by: string | null
  created_by_email: string | null
  created_at: string
  updated_at: string
}

export interface FinanceSummary {
  project: string
  project_name: string
  currency: string
  budget: Budget | null
  distributable_pool: string
  outstanding_balance: string
  expenses: {
    approved_total: string
    by_status: Record<ExpenseStatus, string>
  }
  payments: {
    received_total: string
    by_status: Record<PaymentStatus, string>
  }
  allocations: {
    committed_total: string
    approved_percentage: string
    remaining_pool: string
    by_status: Record<AllocationStatus, string>
  }
}

export interface BudgetPayload {
  approved_amount: string
  currency?: string
  notes?: string
}

export interface CategoryPayload {
  name: string
  code?: string
  is_active?: boolean
  is_recurring?: boolean
}

export interface ExpensePayload {
  project?: string | null
  category: string
  description: string
  amount: string
  currency?: string
  incurred_on?: string | null
  vendor?: string
  reference?: string
}

export interface PaymentPayload {
  project: string
  amount: string
  currency?: string
  received_on?: string | null
  method?: string
  reference?: string
}

export interface AllocationPayload {
  project: string
  user: string
  basis: AllocationBasis
  basis_value?: string | null
  allocated_amount: string
  currency?: string
  description?: string
}

export type { Paginated } from '../../lib/types'
