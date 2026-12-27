// src/features/dashboard/OverviewPanel.tsx

import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'

import { clientsApi } from '../clients/api'
import { membersApi } from '../members/api'
import type { CurrentUser } from '../auth/types'

interface OverviewPanelProps {
  user: CurrentUser
  onReady?: () => void
}

interface Counts {
  clients: number | null
  members: number | null
}

const wavePath =
  'M0,120 C120,60 240,60 360,120 S600,180 720,120 S960,60 1080,120 S1320,180 1440,120 V200 H0 Z'

const revenueSeries = [
  { month: 'Jul', value: 38 },
  { month: 'Aug', value: 52 },
  { month: 'Sep', value: 44 },
  { month: 'Oct', value: 68 },
  { month: 'Nov', value: 61 },
  { month: 'Dec', value: 84 },
]

const chartWidth = 600
const chartHeight = 190
const chartPadding = { top: 22, right: 18, bottom: 30, left: 18 }
const plotWidth = chartWidth - chartPadding.left - chartPadding.right
const plotHeight = chartHeight - chartPadding.top - chartPadding.bottom
const chartMax = Math.max(...revenueSeries.map((item) => item.value))
const chartPoints = revenueSeries.map((item, index) => ({
  ...item,
  x: chartPadding.left + (index / (revenueSeries.length - 1)) * plotWidth,
  y: chartPadding.top + (1 - item.value / chartMax) * plotHeight,
}))
const linePath = chartPoints
  .map((point, index) => `${index === 0 ? 'M' : 'L'}${point.x},${point.y}`)
  .join(' ')
const areaPath = `${linePath} L${chartPoints[chartPoints.length - 1].x},${
  chartHeight - chartPadding.bottom
} L${chartPoints[0].x},${chartHeight - chartPadding.bottom} Z`
const gridRatios = [0.25, 0.5, 0.75, 1]

const pipeline = [
  { label: 'Prospects', value: 12, percent: 55, color: 'bg-sand' },
  { label: 'Active clients', value: 8, percent: 38, color: 'bg-gold' },
  { label: 'Repeat clients', value: 4, percent: 18, color: 'bg-dark' },
]

const teamCapacity = [
  { name: 'Project lead', percent: 78 },
  { name: 'Backend', percent: 64 },
  { name: 'Frontend', percent: 82 },
  { name: 'QA & docs', percent: 45 },
]

const financeSnapshot = [
  { label: 'Approved budget', value: '₱ 480,000', percent: 100, color: 'bg-dark' },
  { label: 'Collected', value: '₱ 312,000', percent: 65, color: 'bg-gold' },
  { label: 'Expenses', value: '₱ 96,000', percent: 20, color: 'bg-sand' },
]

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

function OverviewPanel({ user, onReady }: OverviewPanelProps) {
  const [counts, setCounts] = useState<Counts>({ clients: null, members: null })

  useEffect(() => {
    let active = true
    Promise.all([clientsApi.list({}), membersApi.list({})])
      .then(([clients, members]) => {
        if (active) setCounts({ clients: clients.count, members: members.count })
      })
      .catch(() => {
        // Counts are optional; the rest of the dashboard still works.
      })
      .finally(() => {
        if (active) onReady?.()
      })
    return () => {
      active = false
    }
  }, [onReady])

  const displayName = user.profile?.display_name || user.full_name || user.email

  const kpis = [
    { label: 'Clients', value: counts.clients === null ? '…' : String(counts.clients) },
    { label: 'Team members', value: counts.members === null ? '…' : String(counts.members) },
    { label: 'Active projects', value: '8' },
    { label: 'Open requests', value: '3' },
  ]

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
            Signed in as <span className="font-semibold uppercase">{user.role}</span>. Here is a mock
            snapshot of the studio.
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

      <div className="grid gap-4 lg:grid-cols-3">
        <AnalyticsCard title="Revenue trend" subtitle="Mock · last 6 months" className="lg:col-span-2">
          <svg
            viewBox={`0 0 ${chartWidth} ${chartHeight}`}
            className="h-48 w-full"
            role="img"
            aria-label="Mock revenue trend line chart"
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
                  <text x={chartPadding.left} y={y - 4} fill="#6b6258" fontSize="9" fontWeight="700">
                    ₱{Math.round(chartMax * ratio)}k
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
              <g key={point.month}>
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
                  ₱{point.value}k
                </text>
                <text
                  x={point.x}
                  y={chartHeight - 8}
                  textAnchor="middle"
                  fill="#6b6258"
                  fontSize="10"
                  fontWeight="700"
                >
                  {point.month.toUpperCase()}
                </text>
              </g>
            ))}
          </svg>
        </AnalyticsCard>

        <AnalyticsCard title="Client pipeline" subtitle="Mock">
          <ul className="space-y-4">
            {pipeline.map((row) => (
              <li key={row.label}>
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span>{row.label}</span>
                  <span className="text-secondary">{row.value}</span>
                </div>
                <div className="mt-1 h-2 overflow-hidden rounded-full bg-cream">
                  <div className={`h-full rounded-full ${row.color}`} style={{ width: `${row.percent}%` }} />
                </div>
              </li>
            ))}
          </ul>
        </AnalyticsCard>

        <AnalyticsCard title="Team capacity" subtitle="Mock">
          <ul className="space-y-4">
            {teamCapacity.map((row) => (
              <li key={row.name}>
                <div className="flex items-center justify-between text-xs font-semibold">
                  <span>{row.name}</span>
                  <span className="text-secondary">{row.percent}%</span>
                </div>
                <div className="mt-1 h-2 overflow-hidden rounded-full bg-cream">
                  <div className="h-full rounded-full bg-dark" style={{ width: `${row.percent}%` }} />
                </div>
              </li>
            ))}
          </ul>
        </AnalyticsCard>

        <AnalyticsCard title="Finance snapshot" subtitle="Mock · PHP" className="lg:col-span-2">
          <ul className="space-y-4">
            {financeSnapshot.map((row) => (
              <li key={row.label} className="grid items-center gap-2 sm:grid-cols-[140px_90px_1fr]">
                <span className="text-xs font-semibold">{row.label}</span>
                <span className="text-sm font-bold">{row.value}</span>
                <div className="h-2 overflow-hidden rounded-full bg-cream">
                  <div className={`h-full rounded-full ${row.color}`} style={{ width: `${row.percent}%` }} />
                </div>
              </li>
            ))}
          </ul>
        </AnalyticsCard>
      </div>
    </div>
  )
}

export default OverviewPanel
