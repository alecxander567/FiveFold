// src/features/finance/FinancePanel.tsx
// Finance workspace panel: budgets, expenses, client payments, and member allocations.

import { useCallback, useEffect, useState, type FormEvent } from 'react'

import Modal from '../../components/ui/Modal'
import { useAlert } from '../../components/ui/alert-context'
import { useConfirm } from '../../components/ui/confirm-context'
import { useLoading } from '../../components/ui/loading-context'
import SearchInput from '../../components/ui/SearchInput'
import { useDebouncedValue } from '../../lib/useDebouncedValue'
import { membersApi } from '../members/api'
import type { TeamMember } from '../members/types'
import { projectsApi } from '../projects/api'
import type { ProjectSummary } from '../projects/types'
import { financeApi } from './api'
import type {
  Allocation,
  AllocationBasis,
  AllocationStatus,
  Budget,
  Expense,
  ExpenseCategory,
  ExpenseStatus,
  FinanceSummary,
  Payment,
  PaymentStatus,
} from './types'
import type { CurrentUser } from '../auth/types'

interface FinancePanelProps {
  user: CurrentUser
  onReady?: () => void
}

type FinanceTab = 'expenses' | 'payments' | 'allocations' | 'categories'

const inputClass =
  'mt-1 w-full rounded-lg border border-border bg-white px-3 py-2 text-sm font-normal normal-case tracking-normal outline-none focus:border-gold'

const expenseStatusClasses: Record<ExpenseStatus, string> = {
  draft: 'bg-stone-200 text-secondary',
  approved: 'bg-emerald-100 text-emerald-800',
  rejected: 'bg-red-100 text-red-800',
  voided: 'bg-stone-300 text-secondary',
}

const paymentStatusClasses: Record<PaymentStatus, string> = {
  pending: 'bg-amber-100 text-amber-800',
  received: 'bg-emerald-100 text-emerald-800',
  failed: 'bg-red-100 text-red-800',
  refunded: 'bg-violet-100 text-violet-800',
  voided: 'bg-stone-300 text-secondary',
}

const allocationStatusClasses: Record<AllocationStatus, string> = {
  proposed: 'bg-amber-100 text-amber-800',
  approved: 'bg-sky-100 text-sky-800',
  paid: 'bg-emerald-100 text-emerald-800',
  cancelled: 'bg-stone-300 text-secondary',
}

function FinancePanel({ user, onReady }: FinancePanelProps) {
  const confirm = useConfirm()
  const { runWithLoading } = useLoading()
  const { showAlert } = useAlert()
  const canManage = user.role === 'admin' || user.role === 'co_admin'

  const [projects, setProjects] = useState<ProjectSummary[]>([])
  const [projectId, setProjectId] = useState('')
  const [members, setMembers] = useState<TeamMember[]>([])
  const [categories, setCategories] = useState<ExpenseCategory[]>([])
  const [summary, setSummary] = useState<FinanceSummary | null>(null)
  const [budget, setBudget] = useState<Budget | null>(null)

  const [tab, setTab] = useState<FinanceTab>('expenses')
  const [expenses, setExpenses] = useState<Expense[]>([])
  const [payments, setPayments] = useState<Payment[]>([])
  const [allocations, setAllocations] = useState<Allocation[]>([])
  const [expensePage, setExpensePage] = useState(1)
  const [paymentPage, setPaymentPage] = useState(1)
  const [allocationPage, setAllocationPage] = useState(1)
  const [expenseTotal, setExpenseTotal] = useState(0)
  const [paymentTotal, setPaymentTotal] = useState(0)
  const [allocationTotal, setAllocationTotal] = useState(0)
  const [search, setSearch] = useState('')
  const debouncedSearch = useDebouncedValue(search)

  const [error, setError] = useState('')
  const [reloadToken, setReloadToken] = useState(0)

  const [budgetOpen, setBudgetOpen] = useState(false)
  const [budgetForm, setBudgetForm] = useState({
    approved_amount: '',
    currency: 'PHP',
    notes: '',
  })

  const [expenseOpen, setExpenseOpen] = useState(false)
  const [expenseForm, setExpenseForm] = useState({
    category: '',
    description: '',
    amount: '',
    incurred_on: '',
    vendor: '',
    reference: '',
  })

  const [paymentOpen, setPaymentOpen] = useState(false)
  const [paymentForm, setPaymentForm] = useState({
    amount: '',
    received_on: '',
    method: '',
    reference: '',
  })

  const [allocationOpen, setAllocationOpen] = useState(false)
  const [allocationForm, setAllocationForm] = useState({
    user: '',
    basis: 'fixed' as AllocationBasis,
    basis_value: '',
    allocated_amount: '',
    description: '',
  })

  const [categoryOpen, setCategoryOpen] = useState(false)
  const [editingCategory, setEditingCategory] = useState<ExpenseCategory | null>(null)
  const [categoryName, setCategoryName] = useState('')
  const [categoryCode, setCategoryCode] = useState('')
  const [categoryRecurring, setCategoryRecurring] = useState(false)

  const reload = useCallback(() => setReloadToken((token) => token + 1), [])

  useEffect(() => {
    if (!canManage) return
    let active = true
    Promise.all([
      projectsApi.list({}),
      membersApi.list({}),
      financeApi.listCategories(),
    ])
      .then(([projectResult, memberResult, categoryResult]) => {
        if (!active) return
        setProjects(projectResult.results)
        setMembers(memberResult.results)
        setCategories(categoryResult)
        setProjectId((current) => current || projectResult.results[0]?.id || '')
        if (projectResult.results.length === 0) onReady?.()
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load finance options.')
        onReady?.()
      })
    return () => {
      active = false
    }
  }, [canManage, reloadToken, onReady])

  useEffect(() => {
    if (!projectId) return
    let active = true
    financeApi
      .summary(projectId)
      .then((result) => {
        if (!active) return
        setSummary(result)
        setBudget(result.budget)
        setBudgetForm({
          approved_amount: result.budget?.approved_amount ?? '',
          currency: result.budget?.currency ?? result.currency,
          notes: result.budget?.notes ?? '',
        })
        setError('')
      })
      .catch((err: unknown) => {
        if (!active) return
        setError(err instanceof Error ? err.message : 'Could not load the finance summary.')
      })
      .finally(() => {
        if (active) onReady?.()
      })
    return () => {
      active = false
    }
  }, [projectId, reloadToken, onReady])

  useEffect(() => {
    if (!projectId) return
    let active = true
    financeApi
      .listExpenses({
        project: projectId,
        search: debouncedSearch.trim(),
        page: expensePage,
      })
      .then((result) => {
        if (!active) return
        setExpenses(result.results)
        setExpenseTotal(result.count)
      })
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [projectId, debouncedSearch, expensePage, reloadToken])

  useEffect(() => {
    if (!projectId) return
    let active = true
    financeApi
      .listPayments({
        project: projectId,
        search: debouncedSearch.trim(),
        page: paymentPage,
      })
      .then((result) => {
        if (!active) return
        setPayments(result.results)
        setPaymentTotal(result.count)
      })
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [projectId, debouncedSearch, paymentPage, reloadToken])

  useEffect(() => {
    if (!projectId) return
    let active = true
    financeApi
      .listAllocations({
        project: projectId,
        search: debouncedSearch.trim(),
        page: allocationPage,
      })
      .then((result) => {
        if (!active) return
        setAllocations(result.results)
        setAllocationTotal(result.count)
      })
      .catch(() => undefined)
    return () => {
      active = false
    }
  }, [projectId, debouncedSearch, allocationPage, reloadToken])

  if (!canManage) {
    return (
      <div className="rounded-2xl border border-amber-300 bg-amber-50 p-6 text-sm text-amber-900">
        Finance records are restricted to Administrators and Co-Administrators.
      </div>
    )
  }

  async function runAction(
    action: () => Promise<unknown>,
    loadingMessage: string,
    successTitle: string,
    successMessage: string,
    errorTitle: string,
  ) {
    try {
      await runWithLoading(action, loadingMessage)
      reload()
      showAlert({ tone: 'success', title: successTitle, message: successMessage })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: errorTitle,
        message: err instanceof Error ? err.message : 'The action failed.',
      })
    }
  }

  async function handleBudgetSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!projectId) return
    const wasExisting = Boolean(budget)
    const amount = budgetForm.approved_amount
    const budgetCurrency = budgetForm.currency.trim() || 'PHP'
    try {
      await runWithLoading(
        () =>
          financeApi.setBudget(projectId, {
            approved_amount: budgetForm.approved_amount,
            currency: budgetForm.currency.trim() || undefined,
            notes: budgetForm.notes,
          }),
        'Saving budget…',
      )
      setBudgetOpen(false)
      reload()
      showAlert({
        tone: 'success',
        title: wasExisting ? 'Budget revised' : 'Budget saved',
        message: `Approved budget is set to ${budgetCurrency} ${amount}. Previous amounts stay in the revision history.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not save budget',
        message: err instanceof Error ? err.message : 'Could not save the budget.',
      })
    }
  }

  async function handleExpenseSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!projectId) return
    const description = expenseForm.description.trim()
    try {
      await runWithLoading(
        () =>
          financeApi.createExpense({
            project: projectId,
            category: expenseForm.category,
            description: expenseForm.description,
            amount: expenseForm.amount,
            incurred_on: expenseForm.incurred_on || null,
            vendor: expenseForm.vendor,
            reference: expenseForm.reference,
          }),
        'Saving expense…',
      )
      setExpenseOpen(false)
      setExpenseForm({
        category: '',
        description: '',
        amount: '',
        incurred_on: '',
        vendor: '',
        reference: '',
      })
      reload()
      showAlert({
        tone: 'success',
        title: 'Expense recorded',
        message: `Expense "${description}" was recorded as a draft. Approve it to include it in totals.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not record expense',
        message: err instanceof Error ? err.message : 'Could not record the expense.',
      })
    }
  }

  async function handlePaymentSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!projectId) return
    const amount = paymentForm.amount
    try {
      await runWithLoading(
        () =>
          financeApi.createPayment({
            project: projectId,
            amount: paymentForm.amount,
            received_on: paymentForm.received_on || null,
            method: paymentForm.method,
            reference: paymentForm.reference,
          }),
        'Saving payment…',
      )
      setPaymentOpen(false)
      setPaymentForm({ amount: '', received_on: '', method: '', reference: '' })
      reload()
      showAlert({
        tone: 'success',
        title: 'Payment recorded',
        message: `Payment of ${summary?.currency ?? 'PHP'} ${amount} was recorded as pending.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not record payment',
        message: err instanceof Error ? err.message : 'Could not record the payment.',
      })
    }
  }

  async function handleAllocationSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!projectId) return
    const allocatedAmount = allocationForm.allocated_amount
    const member = members.find((item) => item.id === allocationForm.user)
    const memberName = member?.full_name || member?.email || 'the selected member'
    try {
      await runWithLoading(
        () =>
          financeApi.createAllocation({
            project: projectId,
            user: allocationForm.user,
            basis: allocationForm.basis,
            basis_value:
              allocationForm.basis === 'percentage' ? allocationForm.basis_value : undefined,
            allocated_amount: allocationForm.allocated_amount,
            description: allocationForm.description,
          }),
        'Saving allocation…',
      )
      setAllocationOpen(false)
      setAllocationForm({
        user: '',
        basis: 'fixed',
        basis_value: '',
        allocated_amount: '',
        description: '',
      })
      reload()
      showAlert({
        tone: 'success',
        title: 'Allocation proposed',
        message: `Proposed allocation of ${summary?.currency ?? 'PHP'} ${allocatedAmount} for ${memberName}. Approve it to count it against the pool.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: 'Could not propose allocation',
        message: err instanceof Error ? err.message : 'Could not propose the allocation.',
      })
    }
  }

  function openCategoryCreate() {
    setEditingCategory(null)
    setCategoryName('')
    setCategoryCode('')
    setCategoryRecurring(false)
    setCategoryOpen(true)
  }

  function openCategoryEdit(category: ExpenseCategory) {
    setEditingCategory(category)
    setCategoryName(category.name)
    setCategoryCode(category.code)
    setCategoryRecurring(category.is_recurring)
    setCategoryOpen(true)
  }

  function closeCategoryModal() {
    setCategoryOpen(false)
    setEditingCategory(null)
  }

  async function handleCategorySubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const name = categoryName.trim()
    const editing = editingCategory
    try {
      await runWithLoading(
        () =>
          editing
            ? financeApi.updateCategory(editing.id, {
                name: categoryName,
                is_recurring: categoryRecurring,
              })
            : financeApi.createCategory({
                name: categoryName,
                code: categoryCode,
                is_recurring: categoryRecurring,
              }),
        editing ? 'Updating category…' : 'Creating category…',
      )
      closeCategoryModal()
      setCategoryName('')
      setCategoryCode('')
      setCategoryRecurring(false)
      reload()
      showAlert({
        tone: 'success',
        title: editing ? 'Category updated' : 'Category created',
        message: editing
          ? `Expense category "${name}" was updated.`
          : `Expense category "${name}" was created.`,
      })
    } catch (err) {
      showAlert({
        tone: 'error',
        title: editing ? 'Could not update category' : 'Could not create category',
        message: err instanceof Error ? err.message : 'Could not save the category.',
      })
    }
  }

  async function handleApproveAllocation(allocation: Allocation) {
    const result = await confirm({
      title: 'Approve allocation',
      description: 'Approve this member allocation. Add a reason only to record an authorized exception when the amount exceeds the remaining pool.',
      confirmLabel: 'Approve',
      noteLabel: 'Exception reason (optional)',
      notePlaceholder: 'Required only when the allocation is above the pool',
    })
    if (!result.confirmed) return
    const reason = result.note.trim()
    const memberLabel = allocation.user_name || allocation.user_email
    await runAction(
      () =>
        financeApi.approveAllocation(
          allocation.id,
          reason
            ? { allow_over_allocation: true, exception_reason: reason }
            : {},
        ),
      'Approving allocation…',
      reason ? 'Allocation approved with exception' : 'Allocation approved',
      reason
        ? `Allocation for ${memberLabel} approved. Exception reason: ${reason}.`
        : `Allocation for ${memberLabel} approved.`,
      'Could not approve allocation',
    )
  }

  async function handleVoidExpense(expense: Expense) {
    const result = await confirm({
      title: 'Void expense',
      description: 'The expense is kept for history and excluded from totals.',
      confirmLabel: 'Void expense',
      tone: 'danger',
      noteLabel: 'Reason (optional)',
    })
    if (!result.confirmed) return
    await runAction(
      () => financeApi.voidExpense(expense.id, result.note),
      'Voiding expense…',
      'Expense voided',
      `Expense "${expense.description}" was voided and is excluded from totals.`,
      'Could not void expense',
    )
  }

  async function handleRejectExpense(expense: Expense) {
    const result = await confirm({
      title: 'Reject expense',
      description: 'The expense is kept for history and excluded from totals.',
      confirmLabel: 'Reject expense',
      tone: 'danger',
      noteLabel: 'Reason (optional)',
    })
    if (!result.confirmed) return
    await runAction(
      () => financeApi.rejectExpense(expense.id, result.note),
      'Rejecting expense…',
      'Expense rejected',
      `Expense "${expense.description}" was rejected and is excluded from totals.`,
      'Could not reject expense',
    )
  }

  async function handleCancelAllocation(allocation: Allocation) {
    const result = await confirm({
      title: 'Cancel allocation',
      description: 'The allocation stays in history as cancelled.',
      confirmLabel: 'Cancel allocation',
      tone: 'danger',
      noteLabel: 'Reason (optional)',
    })
    if (!result.confirmed) return
    await runAction(
      () => financeApi.cancelAllocation(allocation.id, result.note),
      'Cancelling allocation…',
      'Allocation cancelled',
      `Allocation for ${allocation.user_name || allocation.user_email} was cancelled.`,
      'Could not cancel allocation',
    )
  }

  async function handlePaymentStatus(payment: Payment, status: PaymentStatus) {
    if (status === 'received' || status === 'refunded') {
      const result = await confirm({
        title: `Mark payment as ${status}`,
        description:
          status === 'received'
            ? 'This records the money as received and reduces the outstanding balance.'
            : 'This marks the received payment as refunded.',
        confirmLabel: status === 'received' ? 'Mark received' : 'Mark refunded',
      })
      if (!result.confirmed) return
    }
    const successTitle =
      status === 'received'
        ? 'Payment received'
        : status === 'failed'
          ? 'Payment failed'
          : status === 'refunded'
            ? 'Payment refunded'
            : 'Payment voided'
    await runAction(
      () => financeApi.changePaymentStatus(payment.id, status),
      'Updating payment…',
      successTitle,
      `Payment of ${payment.currency} ${payment.amount} is marked as ${status}.`,
      'Could not update payment',
    )
  }

  const currency = summary?.currency ?? 'PHP'

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end gap-3">
        <label className="text-xs font-bold uppercase tracking-[0.15em] text-secondary">
          Project
          <select
            value={projectId}
            onChange={(event) => {
              setProjectId(event.target.value)
              setExpensePage(1)
              setPaymentPage(1)
              setAllocationPage(1)
              setSearch('')
            }}
            className={inputClass}
          >
            {projects.length === 0 && <option value="">No projects</option>}
            {projects.map((project) => (
              <option key={project.id} value={project.id}>
                {project.name}
              </option>
            ))}
          </select>
        </label>
        {summary && (
          <span className="mb-2 text-xs font-bold text-secondary">
            Pool: {currency} {summary.distributable_pool} · Remaining:{' '}
            {currency} {summary.allocations.remaining_pool}
          </span>
        )}
      </div>

      {error && <p className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}

      {summary && (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <div className="rounded-2xl border border-border bg-light p-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
              Approved budget
            </p>
            <p className="mt-1 text-xl font-bold">
              {budget ? `${currency} ${budget.approved_amount}` : 'Not set'}
            </p>
          </div>
          <div className="rounded-2xl border border-border bg-light p-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
              Approved expenses
            </p>
            <p className="mt-1 text-xl font-bold">
              {currency} {summary.expenses.approved_total}
            </p>
          </div>
          <div className="rounded-2xl border border-border bg-light p-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
              Payments received
            </p>
            <p className="mt-1 text-xl font-bold">
              {currency} {summary.payments.received_total}
            </p>
          </div>
          <div className="rounded-2xl border border-border bg-light p-4">
            <p className="text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
              Outstanding balance
            </p>
            <p className="mt-1 text-xl font-bold">
              {currency} {summary.outstanding_balance}
            </p>
          </div>
        </div>
      )}

      <section className="rounded-2xl border border-border bg-light p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="section-label">Budget</p>
            {budget ? (
              <>
                <p className="text-lg font-bold">
                  {currency} {budget.approved_amount}
                </p>
                {budget.notes && <p className="text-sm text-secondary">{budget.notes}</p>}
              </>
            ) : (
              <p className="text-sm text-secondary">
                No approved budget yet. Set a budget before approving allocations.
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={() => setBudgetOpen(true)}
            disabled={!projectId}
            className="btn-secondary px-4 py-2 text-xs"
          >
            {budget ? 'Revise budget' : 'Set budget'}
          </button>
        </div>
        {budget && budget.revisions.length > 0 && (
          <ul className="mt-3 space-y-1 border-t border-border pt-3 text-xs text-secondary">
            {budget.revisions.map((revision) => (
              <li key={revision.id}>
                Revision {revision.revision_number}: {revision.currency}{' '}
                {revision.previous_amount ?? '0.00'} → {revision.new_amount}
                {revision.created_by_email ? ` by ${revision.created_by_email}` : ''}
              </li>
            ))}
          </ul>
        )}
      </section>

      <div className="flex flex-wrap items-center gap-2">
        {(['expenses', 'payments', 'allocations', 'categories'] as FinanceTab[]).map((item) => (
          <button
            key={item}
            type="button"
            onClick={() => setTab(item)}
            className={`rounded-full px-4 py-1.5 text-xs font-bold uppercase tracking-[0.1em] ${
              tab === item ? 'bg-dark text-cream' : 'bg-light text-secondary hover:bg-cream'
            }`}
          >
            {item}
          </button>
        ))}
        {tab !== 'categories' && (
          <SearchInput
            value={search}
            onChange={(value) => {
              setSearch(value)
              setExpensePage(1)
              setPaymentPage(1)
              setAllocationPage(1)
            }}
            placeholder="Search…"
          />
        )}
        <div className="ml-auto flex gap-2">
          {tab === 'expenses' && (
            <button
              type="button"
              onClick={() => setExpenseOpen(true)}
              disabled={!projectId}
              className="btn-primary px-4 py-2 text-xs"
            >
              + New expense
            </button>
          )}
          {tab === 'payments' && (
            <button
              type="button"
              onClick={() => setPaymentOpen(true)}
              disabled={!projectId}
              className="btn-primary px-4 py-2 text-xs"
            >
              + New payment
            </button>
          )}
          {tab === 'allocations' && (
            <button
              type="button"
              onClick={() => setAllocationOpen(true)}
              disabled={!projectId}
              className="btn-primary px-4 py-2 text-xs"
            >
              + Propose allocation
            </button>
          )}
        </div>
      </div>

      {tab === 'expenses' && (
        <div className="overflow-hidden rounded-2xl border border-border bg-light">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-sm">
              <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
                <tr>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Description</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Amount</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {expenses.map((expense) => (
                  <tr key={expense.id}>
                    <td className="px-4 py-3 text-xs">{expense.incurred_on}</td>
                    <td className="px-4 py-3">
                      <p className="font-semibold">{expense.description}</p>
                      {expense.vendor && (
                        <p className="text-xs text-secondary">{expense.vendor}</p>
                      )}
                    </td>
                    <td className="px-4 py-3">{expense.category_name}</td>
                    <td className="px-4 py-3 font-semibold">
                      {expense.currency} {expense.amount}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${expenseStatusClasses[expense.status]}`}
                      >
                        {expense.status}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-2 text-xs font-semibold">
                        {expense.status === 'draft' && (
                          <>
                            <button
                              type="button"
                              onClick={() =>
                                void runAction(
                                  () => financeApi.approveExpense(expense.id),
                                  'Approving expense…',
                                  'Expense approved',
                                  `Expense "${expense.description}" is approved and now counts in totals.`,
                                  'Could not approve expense',
                                )
                              }
                              className="text-emerald-700 underline underline-offset-2"
                            >
                              Approve
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleRejectExpense(expense)}
                              className="text-red-700 underline underline-offset-2"
                            >
                              Reject
                            </button>
                          </>
                        )}
                        {(expense.status === 'draft' || expense.status === 'approved') && (
                          <button
                            type="button"
                            onClick={() => void handleVoidExpense(expense)}
                            className="text-secondary underline underline-offset-2"
                          >
                            Void
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {expenses.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-6 text-center text-sm text-secondary">
                      No expenses for this project.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-border px-4 py-3 text-xs text-secondary">
            <span>{expenseTotal} expense(s)</span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={expensePage <= 1}
                onClick={() => setExpensePage((page) => Math.max(1, page - 1))}
                className="underline disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={expensePage * 20 >= expenseTotal}
                onClick={() => setExpensePage((page) => page + 1)}
                className="underline disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {tab === 'payments' && (
        <div className="overflow-hidden rounded-2xl border border-border bg-light">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-sm">
              <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
                <tr>
                  <th className="px-4 py-3">Client</th>
                  <th className="px-4 py-3">Amount</th>
                  <th className="px-4 py-3">Received on</th>
                  <th className="px-4 py-3">Method / reference</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {payments.map((payment) => (
                  <tr key={payment.id}>
                    <td className="px-4 py-3 font-semibold">{payment.client_name}</td>
                    <td className="px-4 py-3 font-semibold">
                      {payment.currency} {payment.amount}
                    </td>
                    <td className="px-4 py-3 text-xs">{payment.received_on ?? '—'}</td>
                    <td className="px-4 py-3 text-xs">
                      {payment.method || '—'}
                      {payment.reference ? ` · ${payment.reference}` : ''}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${paymentStatusClasses[payment.status]}`}
                      >
                        {payment.status}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-2 text-xs font-semibold">
                        {payment.status === 'pending' && (
                          <>
                            <button
                              type="button"
                              onClick={() => void handlePaymentStatus(payment, 'received')}
                              className="text-emerald-700 underline underline-offset-2"
                            >
                              Mark received
                            </button>
                            <button
                              type="button"
                              onClick={() => void handlePaymentStatus(payment, 'failed')}
                              className="text-red-700 underline underline-offset-2"
                            >
                              Mark failed
                            </button>
                          </>
                        )}
                        {payment.status === 'received' && (
                          <button
                            type="button"
                            onClick={() => void handlePaymentStatus(payment, 'refunded')}
                            className="text-violet-700 underline underline-offset-2"
                          >
                            Refund
                          </button>
                        )}
                        {['pending', 'received', 'failed'].includes(payment.status) && (
                          <button
                            type="button"
                            onClick={() => void handlePaymentStatus(payment, 'voided')}
                            className="text-secondary underline underline-offset-2"
                          >
                            Void
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {payments.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-6 text-center text-sm text-secondary">
                      No payments for this project.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-border px-4 py-3 text-xs text-secondary">
            <span>{paymentTotal} payment(s)</span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={paymentPage <= 1}
                onClick={() => setPaymentPage((page) => Math.max(1, page - 1))}
                className="underline disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={paymentPage * 20 >= paymentTotal}
                onClick={() => setPaymentPage((page) => page + 1)}
                className="underline disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {tab === 'allocations' && (
        <div className="overflow-hidden rounded-2xl border border-border bg-light">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[950px] text-left text-sm">
              <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
                <tr>
                  <th className="px-4 py-3">Member</th>
                  <th className="px-4 py-3">Basis</th>
                  <th className="px-4 py-3">Amount</th>
                  <th className="px-4 py-3">Description</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {allocations.map((allocation) => (
                  <tr key={allocation.id}>
                    <td className="px-4 py-3">
                      <p className="font-semibold">
                        {allocation.user_name || allocation.user_email}
                      </p>
                      <p className="text-xs text-secondary">{allocation.user_email}</p>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {allocation.basis === 'percentage'
                        ? `${allocation.basis_value}%`
                        : `Fixed ${allocation.currency} ${allocation.basis_value}`}
                    </td>
                    <td className="px-4 py-3 font-semibold">
                      {allocation.currency} {allocation.allocated_amount}
                    </td>
                    <td className="px-4 py-3 text-xs">{allocation.description || '—'}</td>
                    <td className="px-4 py-3">
                      <span
                        className={`rounded-full px-2 py-1 text-[10px] font-bold uppercase ${allocationStatusClasses[allocation.status]}`}
                      >
                        {allocation.status}
                      </span>
                      {allocation.exception_approved && (
                        <p className="mt-1 text-[10px] text-amber-700">
                          Pool exception: {allocation.exception_reason}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-2 text-xs font-semibold">
                        {allocation.status === 'proposed' && (
                          <>
                            <button
                              type="button"
                              onClick={() => void handleApproveAllocation(allocation)}
                              className="text-emerald-700 underline underline-offset-2"
                            >
                              Approve
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleCancelAllocation(allocation)}
                              className="text-secondary underline underline-offset-2"
                            >
                              Cancel
                            </button>
                          </>
                        )}
                        {allocation.status === 'approved' && (
                          <>
                            <button
                              type="button"
                              onClick={() =>
                                void runAction(
                                  () => financeApi.markAllocationPaid(allocation.id),
                                  'Updating allocation…',
                                  'Allocation marked as paid',
                                  `Allocation for ${allocation.user_name || allocation.user_email} is marked as paid.`,
                                  'Could not mark allocation as paid',
                                )
                              }
                              className="text-emerald-700 underline underline-offset-2"
                            >
                              Mark paid
                            </button>
                            <button
                              type="button"
                              onClick={() => void handleCancelAllocation(allocation)}
                              className="text-secondary underline underline-offset-2"
                            >
                              Cancel
                            </button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {allocations.length === 0 && (
                  <tr>
                    <td colSpan={6} className="px-4 py-6 text-center text-sm text-secondary">
                      No member allocations for this project.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-border px-4 py-3 text-xs text-secondary">
            <span>
              {allocationTotal} allocation(s)
              {summary ? ` · Approved percentage: ${summary.allocations.approved_percentage}%` : ''}
            </span>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={allocationPage <= 1}
                onClick={() => setAllocationPage((page) => Math.max(1, page - 1))}
                className="underline disabled:opacity-40"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={allocationPage * 20 >= allocationTotal}
                onClick={() => setAllocationPage((page) => page + 1)}
                className="underline disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}

      {tab === 'categories' && (
        <div className="space-y-3">
          <div className="flex justify-end">
            <button
              type="button"
              onClick={openCategoryCreate}
              className="btn-primary px-4 py-2 text-xs"
            >
              + New category
            </button>
          </div>
          <div className="overflow-hidden rounded-2xl border border-border bg-light">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-border bg-cream/70 text-[10px] font-bold uppercase tracking-[0.15em] text-secondary">
                <tr>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Code</th>
                  <th className="px-4 py-3">Recurring</th>
                  <th className="px-4 py-3">Active</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {categories.map((category) => (
                  <tr key={category.id}>
                    <td className="px-4 py-3 font-semibold">{category.name}</td>
                    <td className="px-4 py-3 text-xs">{category.code}</td>
                    <td className="px-4 py-3 text-xs">{category.is_recurring ? 'Yes' : 'No'}</td>
                    <td className="px-4 py-3">
                      <div className="flex flex-wrap gap-3 text-xs font-semibold">
                        <button
                          type="button"
                          onClick={() => openCategoryEdit(category)}
                          className="text-secondary underline underline-offset-2"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            void runAction(
                              () =>
                                financeApi.updateCategory(category.id, {
                                  is_active: !category.is_active,
                                }),
                              'Updating category…',
                              'Category updated',
                              `"${category.name}" is now ${category.is_active ? 'inactive' : 'active'}.`,
                              'Could not update category',
                            )
                          }
                          className="underline underline-offset-2"
                        >
                          {category.is_active ? 'Active' : 'Inactive'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {categoryOpen && (
        <Modal
          title={editingCategory ? 'Edit category' : 'New category'}
          onClose={closeCategoryModal}
        >
          <form onSubmit={(event) => void handleCategorySubmit(event)} className="space-y-3">
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Name
              <input
                value={categoryName}
                onChange={(event) => setCategoryName(event.target.value)}
                required
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Code
              <input
                value={categoryCode}
                onChange={(event) => setCategoryCode(event.target.value)}
                required
                disabled={Boolean(editingCategory)}
                placeholder="e.g. marketing"
                className={`${inputClass} disabled:bg-cream disabled:text-secondary`}
              />
              {editingCategory && (
                <span className="mt-1 block text-[11px] font-normal normal-case tracking-normal text-secondary">
                  The category code cannot be changed.
                </span>
              )}
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={categoryRecurring}
                onChange={(event) => setCategoryRecurring(event.target.checked)}
              />
              Recurring cost
            </label>
            <button type="submit" className="btn-primary px-4 py-2 text-sm">
              {editingCategory ? 'Save category' : 'Add category'}
            </button>
          </form>
        </Modal>
      )}

      {budgetOpen && (
        <Modal title={budget ? 'Revise budget' : 'Set budget'} onClose={() => setBudgetOpen(false)}>
          <form onSubmit={(event) => void handleBudgetSubmit(event)} className="space-y-3">
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Approved amount
              <input
                type="number"
                min="0.01"
                step="0.01"
                value={budgetForm.approved_amount}
                onChange={(event) =>
                  setBudgetForm((form) => ({ ...form, approved_amount: event.target.value }))
                }
                required
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Currency
              <input
                value={budgetForm.currency}
                onChange={(event) =>
                  setBudgetForm((form) => ({ ...form, currency: event.target.value }))
                }
                maxLength={3}
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Notes
              <textarea
                value={budgetForm.notes}
                onChange={(event) =>
                  setBudgetForm((form) => ({ ...form, notes: event.target.value }))
                }
                rows={3}
                className={inputClass}
              />
            </label>
            <button type="submit" className="btn-primary px-4 py-2 text-sm">
              Save budget
            </button>
          </form>
        </Modal>
      )}

      {expenseOpen && (
        <Modal title="Record expense" onClose={() => setExpenseOpen(false)}>
          <form onSubmit={(event) => void handleExpenseSubmit(event)} className="space-y-3">
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Category
              <select
                value={expenseForm.category}
                onChange={(event) =>
                  setExpenseForm((form) => ({ ...form, category: event.target.value }))
                }
                required
                className={inputClass}
              >
                <option value="">Select category</option>
                {categories
                  .filter((category) => category.is_active)
                  .map((category) => (
                    <option key={category.id} value={category.id}>
                      {category.name}
                    </option>
                  ))}
              </select>
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Description
              <textarea
                value={expenseForm.description}
                onChange={(event) =>
                  setExpenseForm((form) => ({ ...form, description: event.target.value }))
                }
                required
                rows={2}
                className={inputClass}
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
                Amount
                <input
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={expenseForm.amount}
                  onChange={(event) =>
                    setExpenseForm((form) => ({ ...form, amount: event.target.value }))
                  }
                  required
                  className={inputClass}
                />
              </label>
              <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
                Incurred on
                <input
                  type="date"
                  value={expenseForm.incurred_on}
                  onChange={(event) =>
                    setExpenseForm((form) => ({ ...form, incurred_on: event.target.value }))
                  }
                  className={inputClass}
                />
              </label>
            </div>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
                Vendor
                <input
                  value={expenseForm.vendor}
                  onChange={(event) =>
                    setExpenseForm((form) => ({ ...form, vendor: event.target.value }))
                  }
                  className={inputClass}
                />
              </label>
              <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
                Reference
                <input
                  value={expenseForm.reference}
                  onChange={(event) =>
                    setExpenseForm((form) => ({ ...form, reference: event.target.value }))
                  }
                  className={inputClass}
                />
              </label>
            </div>
            <button type="submit" className="btn-primary px-4 py-2 text-sm">
              Save expense
            </button>
          </form>
        </Modal>
      )}

      {paymentOpen && (
        <Modal title="Record client payment" onClose={() => setPaymentOpen(false)}>
          <form onSubmit={(event) => void handlePaymentSubmit(event)} className="space-y-3">
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Amount
              <input
                type="number"
                min="0.01"
                step="0.01"
                value={paymentForm.amount}
                onChange={(event) =>
                  setPaymentForm((form) => ({ ...form, amount: event.target.value }))
                }
                required
                className={inputClass}
              />
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
                Received on
                <input
                  type="date"
                  value={paymentForm.received_on}
                  onChange={(event) =>
                    setPaymentForm((form) => ({ ...form, received_on: event.target.value }))
                  }
                  className={inputClass}
                />
              </label>
              <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
                Method
                <input
                  value={paymentForm.method}
                  onChange={(event) =>
                    setPaymentForm((form) => ({ ...form, method: event.target.value }))
                  }
                  placeholder="Bank transfer, GCash…"
                  className={inputClass}
                />
              </label>
            </div>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Reference
              <input
                value={paymentForm.reference}
                onChange={(event) =>
                  setPaymentForm((form) => ({ ...form, reference: event.target.value }))
                }
                className={inputClass}
              />
            </label>
            <button type="submit" className="btn-primary px-4 py-2 text-sm">
              Save payment
            </button>
          </form>
        </Modal>
      )}

      {allocationOpen && (
        <Modal title="Propose member allocation" onClose={() => setAllocationOpen(false)}>
          <form onSubmit={(event) => void handleAllocationSubmit(event)} className="space-y-3">
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Member
              <select
                value={allocationForm.user}
                onChange={(event) =>
                  setAllocationForm((form) => ({ ...form, user: event.target.value }))
                }
                required
                className={inputClass}
              >
                <option value="">Select member</option>
                {members.map((member) => (
                  <option key={member.id} value={member.id}>
                    {member.full_name || member.email}
                  </option>
                ))}
              </select>
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
                Basis
                <select
                  value={allocationForm.basis}
                  onChange={(event) =>
                    setAllocationForm((form) => ({
                      ...form,
                      basis: event.target.value as AllocationBasis,
                    }))
                  }
                  className={inputClass}
                >
                  <option value="fixed">Fixed amount</option>
                  <option value="percentage">Percentage</option>
                </select>
              </label>
              {allocationForm.basis === 'percentage' && (
                <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
                  Percentage
                  <input
                    type="number"
                    min="0.01"
                    max="100"
                    step="0.01"
                    value={allocationForm.basis_value}
                    onChange={(event) =>
                      setAllocationForm((form) => ({ ...form, basis_value: event.target.value }))
                    }
                    required
                    className={inputClass}
                  />
                </label>
              )}
            </div>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Allocated amount ({currency})
              <input
                type="number"
                min="0.01"
                step="0.01"
                value={allocationForm.allocated_amount}
                onChange={(event) =>
                  setAllocationForm((form) => ({
                    ...form,
                    allocated_amount: event.target.value,
                  }))
                }
                required
                className={inputClass}
              />
            </label>
            <label className="block text-xs font-bold uppercase tracking-[0.1em] text-secondary">
              Description
              <textarea
                value={allocationForm.description}
                onChange={(event) =>
                  setAllocationForm((form) => ({ ...form, description: event.target.value }))
                }
                rows={2}
                className={inputClass}
              />
            </label>
            <p className="text-xs text-secondary">
              Amounts are entered manually. No automatic share formula is applied until the team
              approves one.
            </p>
            <button type="submit" className="btn-primary px-4 py-2 text-sm">
              Save proposal
            </button>
          </form>
        </Modal>
      )}
    </div>
  )
}

export default FinancePanel
