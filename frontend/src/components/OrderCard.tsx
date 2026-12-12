import type { Order } from '../types/api'
import { cx } from '../utils/cx'
import { formatDate, formatDateTime, formatINR } from '../utils/format'
import { DelayBadge, MissingTrackingBadge, StatusBadge } from './badges'

const label = 'inline-flex items-center rounded-md px-1.5 py-0.5 text-xs font-semibold'

const notRecorded = (text: string) => <span className="text-muted">{text}</span>

export function OrderCard({
  order,
  latest = false,
  matched = false,
  className,
}: {
  order: Order
  /** The customer's most recent order. */
  latest?: boolean
  /** The order the agent's order ID or AWB search identified. */
  matched?: boolean
  className?: string
}) {
  const dispatched =
    order.shipped_at !== null
      ? formatDate(order.shipped_at)
      : order.status === 'packed'
        ? notRecorded('Not yet')
        : notRecorded('Not recorded')
  return (
    <article
      aria-label={`Order ${order.order_id}`}
      data-testid="order-card"
      className={cx(
        'rounded-xl border bg-surface p-4',
        order.delay_state === 'delayed' ? 'border-error/40' : 'border-line',
        matched && 'outline-2 outline-primary',
        className,
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="font-mono text-sm font-semibold text-ink">{order.order_id}</h3>
          {latest && <span className={cx(label, 'bg-espresso text-white')}>Latest</span>}
          {matched && <span className={cx(label, 'bg-primary text-white')}>Matched</span>}
          <StatusBadge status={order.status} />
          <DelayBadge order={order} />
          {order.missing_tracking && <MissingTrackingBadge />}
        </div>
        <span className="text-xs text-muted">
          Ordered{' '}
          <time dateTime={order.created_at} className="tabular-nums">
            {formatDateTime(order.created_at)}
          </time>
        </span>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-3 lg:grid-cols-6">
        <div className="col-span-2 sm:col-span-3 lg:col-span-2">
          <dt className="text-xs text-muted">Items</dt>
          <dd>{order.items}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Courier</dt>
          <dd>{order.courier ?? notRecorded('Not assigned')}</dd>
        </div>
        <div className="min-w-0">
          <dt className="text-xs text-muted">AWB</dt>
          <dd>
            {order.awb ? (
              <span className="break-all font-mono">{order.awb}</span>
            ) : (
              notRecorded('Not available')
            )}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Dispatched</dt>
          <dd className="tabular-nums">{dispatched}</dd>
        </div>
        <div>
          <dt className="text-xs text-muted">Total · pincode</dt>
          <dd className="tabular-nums">
            {formatINR(order.total)} · {order.pincode}
          </dd>
        </div>
      </dl>
    </article>
  )
}
