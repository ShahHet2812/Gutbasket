import { ArrowRight, Search } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'

import { DelayBadge, MultiTicketBadge } from '../components/badges'
import { Button, Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeader } from '../components/ui'
import { inputStyles } from '../components/styles'
import { useDashboardStats, useFlaggedOrders, useMultipleOpen } from '../hooks/queries'
import { cx } from '../utils/cx'
import { formatDateTime, formatNumber, formatPhone, plural } from '../utils/format'

function AttentionCard({
  label,
  value,
  detail,
  to,
  tone = 'neutral',
}: {
  label: string
  value: number
  detail: string
  to: string
  /** Edge colour when the count is non-zero; routine work stays neutral. */
  tone?: 'error' | 'warn' | 'neutral'
}) {
  const flagged = value > 0
  const className = cx(
    'group flex flex-col rounded-xl border bg-surface p-4 transition-colors hover:bg-sunken',
    flagged && tone === 'error' ? 'border-error/40 border-l-4 border-l-error' : 'border-line',
    flagged && tone === 'warn' && 'border-l-4 border-l-warn',
  )
  const body = (
    <>
      <span className="text-sm font-semibold text-ink">{label}</span>
      <span
        className="mt-1 font-serif text-[2rem] leading-tight text-espresso tabular-nums"
        data-testid={`stat-${label}`}
      >
        {formatNumber(value)}
      </span>
      <span className="mt-1 flex-1 text-xs text-muted">{detail}</span>
      <span className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-primary group-hover:underline">
        {flagged ? 'Open list' : 'View'} <ArrowRight className="size-4" aria-hidden />
      </span>
    </>
  )
  // Same-page targets need a native anchor so the browser scrolls to them.
  return to.startsWith('#') ? (
    <a href={to} className={className}>
      {body}
    </a>
  ) : (
    <Link to={to} className={className}>
      {body}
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
    <form
      onSubmit={submit}
      role="search"
      className="flex w-full min-w-0 flex-col gap-2 min-[400px]:flex-row sm:w-auto"
    >
      <label htmlFor="quick-search" className="sr-only">
        Quick order search
      </label>
      <input
        id="quick-search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder="Phone, order ID or AWB"
        className={cx(inputStyles, 'sm:w-72')}
      />
      <Button type="submit">
        <Search className="size-4" aria-hidden /> Search
      </Button>
    </form>
  )
}

function DelayedQueue() {
  const delayed = useFlaggedOrders('delayed', 5)
  const items = delayed.data?.pages[0]?.items ?? []
  const total = delayed.data?.pages[0]?.total ?? 0
  return (
    <Card as="section" aria-labelledby="delayed-heading">
      <CardHeader
        id="delayed-heading"
        title="Delayed shipments"
        description="Longest since dispatch first"
        action={
          total > items.length ? (
            <Link to="/orders?view=delayed" className="text-sm font-semibold text-primary underline">
              All {formatNumber(total)}
            </Link>
          ) : undefined
        }
      />
      {delayed.isPending && <LoadingState />}
      {delayed.isError && (
        <div className="p-4">
          <ErrorState message={delayed.error.message} onRetry={() => delayed.refetch()} />
        </div>
      )}
      {delayed.isSuccess && items.length === 0 && (
        <EmptyState
          title="No delayed shipments"
          description="Every dispatched order is within the threshold."
        />
      )}
      {items.length > 0 && (
        <ul className="divide-y divide-line" data-testid="delayed-list">
          {items.map((o) => (
            <li key={o.order_id}>
              <Link
                to={`/orders?q=${o.order_id}&type=order_id`}
                className="flex min-h-11 flex-wrap items-center justify-between gap-2 px-4 py-3 hover:bg-sunken sm:px-5"
              >
                <span className="min-w-0">
                  <span className="block font-mono text-sm font-semibold">{o.order_id}</span>
                  <span className="block truncate text-xs text-muted">
                    {o.customer_name} · {o.courier ?? 'No courier'}
                  </span>
                </span>
                <DelayBadge order={o} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

function RepeatChasers() {
  const multi = useMultipleOpen(1, 5)
  return (
    <Card as="section" aria-labelledby="repeat-chasers" id="repeat-chasers-section">
      <CardHeader
        id="repeat-chasers"
        title="Customers chasing more than once"
        description="More than one open ticket: reply once, then close the duplicates"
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
        <>
          <ul className="divide-y divide-line">
            {multi.data.items.map((c) => (
              <li key={c.customer_phone}>
                <Link
                  to={`/tickets?phone=${c.customer_phone}`}
                  className="flex min-h-11 flex-wrap items-center justify-between gap-2 px-4 py-3 hover:bg-sunken sm:px-5"
                >
                  <span className="min-w-0">
                    <span className="block text-sm font-semibold">
                      {c.customer_name ?? 'Unknown customer'}
                    </span>
                    <span className="block text-xs text-muted tabular-nums">
                      {formatPhone(c.customer_phone)} · last {formatDateTime(c.last_ticket_at)}
                    </span>
                  </span>
                  <MultiTicketBadge count={c.open_ticket_count} />
                </Link>
              </li>
            ))}
          </ul>
          {multi.data.total > multi.data.items.length && (
            <p className="border-t border-line px-4 py-3 text-xs text-muted sm:px-5">
              Showing {multi.data.items.length} of {formatNumber(multi.data.total)} customers, most open
              tickets first.
            </p>
          )}
        </>
      )}
    </Card>
  )
}

export function DashboardPage() {
  const stats = useDashboardStats()
  const s = stats.data

  return (
    <>
      <PageHeader
        title="What needs attention?"
        description={
          s ? (
            <>
              Snapshot as of{' '}
              <time dateTime={s.as_of} className="tabular-nums">
                {formatDateTime(s.as_of)}
              </time>
              . {plural(s.orders_requiring_attention, 'order')} need action; each count opens its list.
            </>
          ) : (
            'Live counts from the order and ticket database.'
          )
        }
        actions={<QuickSearch />}
      />

      {stats.isPending && <LoadingState label="Loading metrics…" />}
      {stats.isError && <ErrorState message={stats.error.message} onRetry={() => stats.refetch()} />}
      {s && (
        <>
          <section
            aria-label="Needs attention"
            className="grid grid-cols-1 gap-3 min-[480px]:grid-cols-2 lg:grid-cols-3 desk:grid-cols-5"
          >
            <AttentionCard
              label="Delayed shipments"
              value={s.delayed_shipments}
              detail={`Dispatched more than ${s.delayed_threshold_days} days ago, not delivered`}
              to="/orders?view=delayed"
              tone="error"
            />
            <AttentionCard
              label="Dispatch date unavailable"
              value={s.dispatch_date_unavailable}
              detail="Shipped with no dispatch date, so a delay cannot be confirmed"
              to="/orders?view=dispatch-unknown"
              tone="warn"
            />
            <AttentionCard
              label="Shipped without tracking"
              value={s.shipped_missing_tracking}
              detail="No courier or AWB on record"
              to="/orders?view=missing-tracking"
              tone="warn"
            />
            <AttentionCard
              label="Open tickets"
              value={s.open_tickets}
              detail="Newest first in the ticket queue"
              to="/tickets"
            />
            <AttentionCard
              label="Customers with multiple open tickets"
              value={s.customers_with_multiple_open_tickets}
              detail="Likely chasing the same order"
              to="#repeat-chasers-section"
              tone="warn"
            />
          </section>

          <p className="mt-4 text-sm text-muted tabular-nums">
            Order book: {formatNumber(s.total_orders)} orders · {formatNumber(s.orders_packed)} packed ·{' '}
            {formatNumber(s.orders_shipped)} shipped · {formatNumber(s.orders_delivered)} delivered ·{' '}
            {formatNumber(s.orders_returned)} returned.{' '}
            <Link to="/analytics" className="font-semibold text-primary underline">
              Breakdowns in Analytics
            </Link>
          </p>
        </>
      )}

      <h2 className="mt-8 mb-3 text-xl text-espresso">Exception queue</h2>
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <DelayedQueue />
        <RepeatChasers />
      </div>
    </>
  )
}
