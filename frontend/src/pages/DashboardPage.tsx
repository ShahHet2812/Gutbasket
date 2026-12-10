import {
  AlertTriangle,
  CheckCircle2,
  MessageSquareWarning,
  Package,
  Search,
  TicketCheck,
  Truck,
  Users,
} from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { DelayedBadge, MultiTicketBadge, StatusBadge } from '../components/badges'
import { Button, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeader } from '../components/ui'
import { cx } from '../utils/cx'
import { useDashboardStats, useDelayedOrders, useMultipleOpen } from '../hooks/queries'
import { formatDate, formatDateTime, formatNumber, formatPhone } from '../utils/format'

function StatCard({
  label,
  value,
  icon,
  tone = 'neutral',
  hint,
  to,
}: {
  label: string
  value: number
  icon: ReactNode
  tone?: 'neutral' | 'warning'
  hint?: string
  to: string
}) {
  return (
    <Link
      to={to}
      className="group rounded-xl border border-ink-200 bg-white p-5 shadow-sm shadow-ink-900/5 transition hover:border-brew-300"
    >
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium text-ink-500">{label}</p>
        <span
          className={cx(
            'rounded-lg p-2',
            tone === 'warning' ? 'bg-red-50 text-red-600' : 'bg-brew-50 text-brew-700',
          )}
        >
          {icon}
        </span>
      </div>
      <p className="mt-3 text-3xl font-semibold tracking-tight text-ink-900" data-testid={`stat-${label}`}>
        {formatNumber(value)}
      </p>
      {hint && <p className="mt-1 text-xs text-ink-500">{hint}</p>}
    </Link>
  )
}

function QuickSearch() {
  const navigate = useNavigate()
  const [q, setQ] = useState('')
  const submit = (e: FormEvent) => {
    e.preventDefault()
    if (q.trim()) navigate(`/orders?q=${encodeURIComponent(q.trim())}`)
  }
  return (
    <form onSubmit={submit} role="search" className="flex w-full gap-2 sm:w-auto">
      <label htmlFor="quick-search" className="sr-only">
        Quick order search
      </label>
      <input
        id="quick-search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder="Phone, order ID or AWB"
        className="w-full min-w-0 rounded-lg border border-ink-200 bg-white px-3 py-2 text-sm placeholder:text-ink-400 sm:w-64"
      />
      <Button type="submit">
        <Search className="size-4" aria-hidden /> Search
      </Button>
    </form>
  )
}

export function DashboardPage() {
  const stats = useDashboardStats()
  const delayed = useDelayedOrders(1, 5)
  const multi = useMultipleOpen(1, 5)

  return (
    <>
      <PageHeader
        title="Dashboard"
        description={
          stats.data
            ? `Live figures from the order database, as of ${formatDateTime(stats.data.as_of)}.`
            : 'Live figures from the order database.'
        }
        actions={<QuickSearch />}
      />

      {stats.isPending && <LoadingState label="Loading metrics…" />}
      {stats.isError && <ErrorState message={stats.error.message} onRetry={() => stats.refetch()} />}
      {stats.data && (
        <section aria-label="Key metrics" className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <StatCard
            label="Total orders"
            value={stats.data.total_orders}
            icon={<Package className="size-4" />}
            to="/analytics"
          />
          <StatCard
            label="Orders shipped"
            value={stats.data.orders_shipped}
            icon={<Truck className="size-4" />}
            hint={`${stats.data.orders_packed} packed, awaiting dispatch`}
            to="/analytics"
          />
          <StatCard
            label="Orders delivered"
            value={stats.data.orders_delivered}
            icon={<CheckCircle2 className="size-4" />}
            to="/analytics"
          />
          <StatCard
            label="Orders requiring attention"
            value={stats.data.orders_requiring_attention}
            icon={<AlertTriangle className="size-4" />}
            tone="warning"
            hint={`${stats.data.delayed_shipments} shipped > 7 days ago · ${stats.data.shipped_missing_tracking} missing tracking`}
            to="/orders"
          />
          <StatCard
            label="Open tickets"
            value={stats.data.open_tickets}
            icon={<TicketCheck className="size-4" />}
            to="/tickets"
          />
          <StatCard
            label="Customers with multiple open tickets"
            value={stats.data.customers_with_multiple_open_tickets}
            icon={<Users className="size-4" />}
            tone="warning"
            to="/tickets"
          />
        </section>
      )}

      <div className="mt-6 grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Card as="section">
          <CardHeader
            title="Delayed shipments"
            description="Shipped more than 7 days ago and still not delivered"
            icon={<AlertTriangle className="size-4" />}
            action={
              <Link to="/orders" className="text-sm font-medium text-brew-700 hover:underline">
                View all
              </Link>
            }
          />
          {delayed.isPending && <LoadingState />}
          {delayed.isError && (
            <div className="p-4">
              <ErrorState message={delayed.error.message} onRetry={() => delayed.refetch()} />
            </div>
          )}
          {delayed.data && delayed.data.items.length === 0 && (
            <EmptyState title="No delayed shipments" description="Every shipped order is within 7 days." />
          )}
          {delayed.data && delayed.data.items.length > 0 && (
            <ul className="divide-y divide-ink-100" data-testid="delayed-list">
              {delayed.data.items.map((o) => (
                <li key={o.order_id}>
                  <Link
                    to={`/orders?q=${o.order_id}`}
                    className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 hover:bg-ink-50"
                  >
                    <div className="min-w-0">
                      <p className="font-mono text-sm font-medium text-ink-900">{o.order_id}</p>
                      <p className="truncate text-xs text-ink-500">
                        {o.customer_name} · {o.courier ?? 'No courier'} · ordered {formatDate(o.created_at)}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <StatusBadge status={o.status} />
                      <DelayedBadge days={o.days_since_created} />
                    </div>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card as="section">
          <CardHeader
            title="Customers with multiple open tickets"
            description="Likely chasing the same issue; prioritise these"
            icon={<MessageSquareWarning className="size-4" />}
            action={
              <Link to="/tickets" className="text-sm font-medium text-brew-700 hover:underline">
                Open tickets
              </Link>
            }
          />
          {multi.isPending && <LoadingState />}
          {multi.isError && (
            <div className="p-4">
              <ErrorState message={multi.error.message} onRetry={() => multi.refetch()} />
            </div>
          )}
          {multi.data && multi.data.items.length === 0 && (
            <EmptyState title="No repeat chasers" description="No customer has more than one open ticket." />
          )}
          {multi.data && multi.data.items.length > 0 && (
            <ul className="divide-y divide-ink-100">
              {multi.data.items.map((c) => (
                <li key={c.customer_phone}>
                  <Link
                    to={`/orders?q=${c.customer_phone}`}
                    className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 hover:bg-ink-50"
                  >
                    <div>
                      <p className="text-sm font-medium text-ink-900">
                        {c.customer_name ?? 'Unknown customer'}
                      </p>
                      <p className="text-xs text-ink-500">
                        {formatPhone(c.customer_phone)} · {c.ticket_ids.join(', ')}
                      </p>
                    </div>
                    <MultiTicketBadge count={c.open_ticket_count} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  )
}
