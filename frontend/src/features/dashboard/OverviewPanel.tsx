// src/features/dashboard/OverviewPanel.tsx

import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'

import { clientsApi } from '../clients/api'
import { financeApi } from '../finance/api'
import type { Expense, Payment } from '../finance/types'
import { membersApi } from '../members/api'
import type { TeamMember } from '../members/types'
import { projectsApi } from '../projects/api'
import { requestsApi } from '../requests/api'
import type { CurrentUser } from '../auth/types'

interface OverviewPanelProps {
  user: CurrentUser
  onReady?: () => void
  children?: ReactNode
}

interface RevenuePoint {
  key: string
  label: string
  cents: number
}

interface FinanceSnapshot {
  currency: string
  mixedCurrencies: boolean
  hasData: boolean
  receivedCents: number
  expensesCents: number
  pendingCents: number
  monthly: RevenuePoint[]
}

interface OverviewData {
  clientsTotal: number | null
  pipeline: {
    prospect: number | null
    active: number | null
    inactive: number | null
  }
  members: TeamMember[] | null
  activeProjects: number | null
  openRequests: number | null
  finance: FinanceSnapshot | null
}

const EMPTY_DATA: OverviewData = {
  clientsTotal: null,
  pipeline: { prospect: null, active: null, inactive: null },
  members: null,
  activeProjects: null,
  openRequests: null,
  finance: null,
}

const wavePath =
  'M0,120 C120,60 240,60 360,120 S600,180 720,120 S960,60 1080,120 S1320,180 1440,120 V200 H0 Z'

const chartWidth = 600
const chartHeight = 190
const chartPadding = { top: 22, right: 18, bottom: 30, left: 18 }
const plotWidth = chartWidth - chartPadding.left - chartPadding.right
const plotHeight = chartHeight - chartPadding.top - chartPadding.bottom
const gridRatios = [0.25, 0.5, 0.75, 1]

async function optional<T>(promise: Promise<T>): Promise<T | null> {
  try {
    return await promise
  } catch {
    return null
  }
}

async function loadAllPages<T>(
  fetchPage: (page: number) => Promise<{ next: string | null; results: T[] }>,
): Promise<T[]> {
  const rows: T[] = []
  let page = 1
  while (page <= 50) {
    const result = await fetchPage(page)
    rows.push(...result.results)
    if (!result.next) break
    page += 1
  }
  return rows
}

function toCents(value: string): number {
  const amount = Number(value)
  return Number.isFinite(amount) ? Math.round(amount * 100) : 0
}

function formatCount(value: number | null): string {
  return value === null ? '…' : String(value)
}

function formatMoney(cents: number, currency: string): string {
  try {
    return new Intl.NumberFormat(undefined, {
      style: 'currency',
      currency,
      maximumFractionDigits: 2,
    }).format(cents / 100)
  } catch {
    return `${currency} ${(cents / 100).toFixed(2)}`
  }
}

function formatCompactMoney(cents: number, currency: string): string {
  try {
    return new Intl.NumberFormat(undefined, {
      style: 'currency',
      currency,
      notation: 'compact',
      maximumFractionDigits: 1,
    }).format(cents / 100)
  } catch {
    return `${currency} ${Math.round(cents / 100)}`
  }
}

function buildLastSixMonths(): RevenuePoint[] {
  const now = new Date()
  return Array.from({ length: 6 }, (_, index) => {
    const date = new Date(now.getFullYear(), now.getMonth() - (5 - index), 1)
    return {
      key: `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`,
      label: date.toLocaleString('en', { month: 'short' }),
      cents: 0,
    }
  })
}

function buildFinanceSnapshot(payments: Payment[], expenses: Expense[]): FinanceSnapshot {
  const totals = new Map<
    string,
    { receivedCents: number; expensesCents: number; pendingCents: number }
  >()
  const totalsFor = (currency: string) => {
    const existing = totals.get(currency)
    if (existing) return existing
    const created = { receivedCents: 0, expensesCents: 0, pendingCents: 0 }
    totals.set(currency, created)
    return created
  }

  payments.forEach((payment) => {
    const row = totalsFor(payment.currency || 'PHP')
    if (payment.status === 'received') row.receivedCents += toCents(payment.amount)
    if (payment.status === 'pending') row.pendingCents += toCents(payment.amount)
  })
  expenses.forEach((expense) => {
    const row = totalsFor(expense.currency || 'PHP')
    row.expensesCents += toCents(expense.amount)
  })

  const rows = [...totals.entries()].sort(
    (left, right) =>
      right[1].receivedCents + right[1].expensesCents - (left[1].receivedCents + left[1].expensesCents),
  )
  const primary = rows[0]
  const currency = primary?.[0] ?? 'PHP'
  const monthly = buildLastSixMonths()

  if (primary) {
    payments.forEach((payment) => {
      if (payment.status !== 'received' || payment.currency !== currency) return
      const key = (payment.received_on || payment.created_at).slice(0, 7)
      const point = monthly.find((item) => item.key === key)
      if (point) point.cents += toCents(payment.amount)
    })
  }

  return {
    currency,
    mixedCurrencies: rows.length > 1,
    hasData: rows.length > 0,
    receivedCents: primary?.[1].receivedCents ?? 0,
    expensesCents: primary?.[1].expensesCents ?? 0,
    pendingCents: primary?.[1].pendingCents ?? 0,
    monthly,
  }
}

async function loadFinanceSnapshot(): Promise<FinanceSnapshot> {
  const [payments, expenses] = await Promise.all([
    loadAllPages((page) => financeApi.listPayments({ ordering: '-received_on', page })),
    loadAllPages((page) => financeApi.listExpenses({ status: 'approved', page })),
  ])
  return buildFinanceSnapshot(payments, expenses)
}

interface AnalyticsCardProps {
  title: string
  subtitle?: string
  className?: string
  children: ReactNode
}

function AnalyticsCard({ title, subtitle, className = '', children }: AnalyticsCardProps) {
  return (
    <div className={`rounded-2xl border border-border bg-light p-5 ${className}`}>
      <div className="flex items-baseline justify-between gap-3">
        <h4 className="font-bold">{title}</h4>
        {subtitle && <span className="text-xs text-secondary">{subtitle}</span>}
      </div>
      <div className="mt-4">{children}</div>
    </div>
  )
}

function OverviewPanel({ user, onReady, children }: OverviewPanelProps) {
  const [data, setData] = useState<OverviewData>(EMPTY_DATA)
  const canViewFinance = user.role === 'admin' || user.role === 'co_admin'

  useEffect(() => {
    let active = true

    async function loadOverview() {
      const [
        clientsTotal,
        prospect,
        activeClients,
        inactiveClients,
        members,
        activeProjects,
        openRequests,
        finance,
      ] = await Promise.all([
        optional(clientsApi.list({}).then((result) => result.count)),
        optional(clientsApi.list({ status: 'prospect' }).then((result) => result.count)),
        optional(clientsApi.list({ status: 'active' }).then((result) => result.count)),
        optional(clientsApi.list({ status: 'inactive' }).then((result) => result.count)),
        optional(
          loadAllPages((page) =>
            membersApi.list({ approval_status: 'approved', page }),
          ),
        ),
        optional(
          Promise.all([
            projectsApi.list({ status: 'planning' }),
            projectsApi.list({ status: 'in_progress' }),
            projectsApi.list({ status: 'on_hold' }),
            projectsApi.list({ status: 'review' }),
          ]).then((results) => results.reduce((total, result) => total + result.count, 0)),
        ),
        optional(
          Promise.all([
            requestsApi.listSubmissions({ status: 'new' }),
            requestsApi.listSubmissions({ status: 'reviewing' }),
            requestsApi.listSubmissions({ status: 'needs_clarification' }),
          ]).then((results) => results.reduce((total, result) => total + result.count, 0)),
        ),
        canViewFinance ? optional(loadFinanceSnapshot()) : Promise.resolve(null),
      ])

      if (!active) return
      setData({
        clientsTotal,
        pipeline: { prospect, active: activeClients, inactive: inactiveClients },
        members,
        activeProjects,
        openRequests,
        finance,
      })
    }

    void loadOverview().finally(() => {
      if (active) onReady?.()
    })
    return () => {
      active = false
    }
  }, [canViewFinance, onReady])

  const displayName = user.profile?.display_name || user.full_name || user.email
  const members = data.members
  const pipelineTotal =
    (data.pipeline.prospect ?? 0) + (data.pipeline.active ?? 0) + (data.pipeline.inactive ?? 0)

  const kpis = [
    { label: 'Clients', value: formatCount(data.clientsTotal) },
    { label: 'Team members', value: formatCount(members === null ? null : members.length) },
    { label: 'Active projects', value: formatCount(data.activeProjects) },
    { label: 'Open requests', value: formatCount(data.openRequests) },
  ]

  const pipeline = [
    { label: 'Prospects', value: data.pipeline.prospect, color: 'bg-sand' },
    { label: 'Active clients', value: data.pipeline.active, color: 'bg-gold' },
    { label: 'Inactive clients', value: data.pipeline.inactive, color: 'bg-dark' },
  ].map((row) => ({
    ...row,
    percent:
      row.value !== null && pipelineTotal > 0 ? Math.round((row.value / pipelineTotal) * 100) : 0,
  }))

  const availability = { available: 0, busy: 0, unavailable: 0 }
  members?.forEach((member) => {
    const status = member.profile?.availability_status
    if (status === 'busy' || status === 'unavailable') availability[status] += 1
    else availability.available += 1
  })
  const memberTotal = members?.length ?? 0
  const teamAvailability = [
    { label: 'Available', value: availability.available, color: 'bg-emerald-600' },
    { label: 'Busy', value: availability.busy, color: 'bg-gold' },
    { label: 'Unavailable', value: availability.unavailable, color: 'bg-dark' },
  ].map((row) => ({
    ...row,
    percent: memberTotal > 0 ? Math.round((row.value / memberTotal) * 100) : 0,
  }))

  const finance = data.finance
  const financeRows =
    finance === null
      ? []
      : [
          {
            label: 'Received',
            value: formatMoney(finance.receivedCents, finance.currency),
            cents: finance.receivedCents,
            color: 'bg-gold',
          },
          {
            label: 'Approved expenses',
            value: formatMoney(finance.expensesCents, finance.currency),
            cents: finance.expensesCents,
            color: 'bg-sand',
          },
          {
            label: 'Pending payments',
            value: formatMoney(finance.pendingCents, finance.currency),
            cents: finance.pendingCents,
            color: 'bg-dark',
          },
        ]
  const financeMax = Math.max(...financeRows.map((row) => row.cents), 1)
  const chartMax = Math.max(...(finance?.monthly.map((point) => point.cents) ?? [0]), 1)
  const chartPoints =
    finance?.monthly.map((point, index) => ({
      ...point,
      x: chartPadding.left + (index / Math.max(finance.monthly.length - 1, 1)) * plotWidth,
      y: chartPadding.top + (1 - point.cents / chartMax) * plotHeight,
    })) ?? []
  const linePath = chartPoints
    .map((point, index) => `${index === 0 ? 'M' : 'L'}${point.x},${point.y}`)
    .join(' ')
  const areaPath =
    chartPoints.length > 0
      ? `${linePath} L${chartPoints[chartPoints.length - 1].x},${
          chartHeight - chartPadding.bottom
        } L${chartPoints[0].x},${chartHeight - chartPadding.bottom} Z`
      : ''

  return (
    <div className="space-y-6">
      <section className="relative overflow-hidden rounded-2xl bg-dark p-8 text-cream md:p-10">
        <div className="hero-wave" aria-hidden="true">
          <svg className="wave-a" viewBox="0 0 1440 200" preserveAspectRatio="none">
            <path d={wavePath} fill="#a17d56" />
          </svg>
          <svg className="wave-b" viewBox="0 0 1440 200" preserveAspectRatio="none">
            <path d={wavePath} fill="#d5b997" />
          </svg>
        </div>

        <div className="relative z-10">
          <p className="section-label">Welcome back</p>
          <h3 className="text-3xl font-bold tracking-tight md:text-4xl">{displayName}</h3>
          <p className="mt-2 max-w-xl text-sm text-secondary-inverse">
            Signed in as <span className="font-semibold uppercase">{user.role}</span>. Here is the
            live snapshot of the studio.
          </p>

          <div className="mt-7 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {kpis.map((kpi) => (
              <div
                key={kpi.label}
                className="rounded-xl border border-cream/15 bg-white/5 p-4 backdrop-blur-sm"
              >
                <p className="text-2xl font-extrabold tracking-tight">{kpi.value}</p>
                <p className="mt-1 text-xs font-semibold uppercase tracking-wide text-secondary-inverse">
                  {kpi.label}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {children}

      <div className="grid gap-4 lg:grid-cols-3">
        {canViewFinance && (
          <AnalyticsCard
            title="Revenue trend"
            subtitle={
              finance === null
                ? 'Unavailable'
                : `${finance.currency} · last 6 months`
            }
            className="lg:col-span-2"
          >
            {finance === null ? (
              <p className="py-16 text-center text-sm text-secondary">
                Finance data could not load.
              </p>
            ) : !finance.hasData || finance.monthly.every((point) => point.cents === 0) ? (
              <p className="py-16 text-center text-sm text-secondary">
                No received payments in the last 6 months.
              </p>
            ) : (
              <svg
                viewBox={`0 0 ${chartWidth} ${chartHeight}`}
                className="h-48 w-full"
                role="img"
                aria-label="Received payments over the last 6 months"
              >
                <defs>
                  <linearGradient id="revenue-fill" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#a17d56" stopOpacity="0.35" />
                    <stop offset="100%" stopColor="#a17d56" stopOpacity="0" />
                  </linearGradient>
                </defs>

                {gridRatios.map((ratio) => {
                  const y = chartPadding.top + (1 - ratio) * plotHeight
                  return (
                    <g key={ratio}>
                      <line
                        x1={chartPadding.left}
                        x2={chartWidth - chartPadding.right}
                        y1={y}
                        y2={y}
                        stroke="#e1d8cc"
                        strokeDasharray="4 6"
                        strokeWidth="1"
                      />
                      <text
                        x={chartPadding.left}
                        y={y - 4}
                        fill="#6b6258"
                        fontSize="9"
                        fontWeight="700"
                      >
                        {formatCompactMoney(chartMax * ratio, finance.currency)}
                      </text>
                    </g>
                  )
                })}

                <path d={areaPath} fill="url(#revenue-fill)" />
                <path
                  d={linePath}
                  fill="none"
                  stroke="#a17d56"
                  strokeWidth="3"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />

                {chartPoints.map((point) => (
                  <g key={point.key}>
                    <circle
                      cx={point.x}
                      cy={point.y}
                      r="5"
                      fill="#f5efe7"
                      stroke="#a17d56"
                      strokeWidth="3"
                    />
                    <text
                      x={point.x}
                      y={point.y - 12}
                      textAnchor="middle"
                      fill="#211e1b"
                      fontSize="10"
                      fontWeight="800"
                    >
                      {formatCompactMoney(point.cents, finance.currency)}
                    </text>
                    <text
                      x={point.x}
                      y={chartHeight - 8}
                      textAnchor="middle"
                      fill="#6b6258"
                      fontSize="10"
                      fontWeight="700"
                    >
                      {point.label.toUpperCase()}
                    </text>
                  </g>
                ))}
              </svg>
            )}
          </AnalyticsCard>
        )}

        <AnalyticsCard title="Client pipeline" subtitle="Live" className={canViewFinance ? '' : 'lg:col-span-2'}>
          <ul className="space-y-4">
            {pipeline.map((row) => (
              <li key={row.label}>
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span>{row.label}</span>
                  <span className="text-secondary">{formatCount(row.value)}</span>
                </div>
                <div className="mt-1 h-2 overflow-hidden rounded-full bg-cream">
                  <div
                    className={`h-full rounded-full ${row.color}`}
                    style={{ width: `${row.percent}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        </AnalyticsCard>

        <AnalyticsCard title="Team availability" subtitle="Live">
          <ul className="space-y-4">
            {teamAvailability.map((row) => (
              <li key={row.label}>
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span>{row.label}</span>
                  <span className="text-secondary">{row.value}</span>
                </div>
                <div className="mt-1 h-2 overflow-hidden rounded-full bg-cream">
                  <div
                    className={`h-full rounded-full ${row.color}`}
                    style={{ width: `${row.percent}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        </AnalyticsCard>

        {canViewFinance && (
          <AnalyticsCard
            title="Finance snapshot"
            subtitle={
              finance === null
                ? 'Unavailable'
                : `${finance.currency}${finance.mixedCurrencies ? ' · multiple currencies' : ''}`
            }
            className="lg:col-span-2"
          >
            {finance === null ? (
              <p className="py-6 text-center text-sm text-secondary">
                Finance data could not load.
              </p>
            ) : !finance.hasData ? (
              <p className="py-6 text-center text-sm text-secondary">No finance records yet.</p>
            ) : (
              <>
                <ul className="space-y-4">
                  {financeRows.map((row) => (
                    <li
                      key={row.label}
                      className="grid items-center gap-2 sm:grid-cols-[140px_130px_1fr]"
                    >
                      <span className="text-xs font-semibold">{row.label}</span>
                      <span className="text-sm font-bold">{row.value}</span>
                      <div className="h-2 overflow-hidden rounded-full bg-cream">
                        <div
                          className={`h-full rounded-full ${row.color}`}
                          style={{ width: `${Math.round((row.cents / financeMax) * 100)}%` }}
                        />
                      </div>
                    </li>
                  ))}
                </ul>
                {finance.mixedCurrencies && (
                  <p className="mt-3 text-xs text-secondary">
                    Figures show {finance.currency}. Other currencies are not included.
                  </p>
                )}
              </>
            )}
          </AnalyticsCard>
        )}
      </div>
    </div>
  )
}

export default OverviewPanel
