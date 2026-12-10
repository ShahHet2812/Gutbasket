import { formatDateTime, formatINR } from '../utils/format'
import type { Order } from '../types/api'
import { DelayedBadge, MissingTrackingBadge, StatusBadge } from './badges'
import { cx } from '../utils/cx'

export function OrderCard({ order, highlighted = false }: { order: Order; highlighted?: boolean }) {
  return (
    <article
      aria-label={`Order ${order.order_id}`}
      data-testid="order-card"
      className={cx(
        'rounded-lg border bg-white p-4',
        order.is_delayed ? 'border-red-200' : 'border-ink-200',
        highlighted && 'ring-2 ring-brew-300',
      )}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <h3 className="font-mono text-sm font-semibold text-ink-900">{order.order_id}</h3>
          {highlighted && (
            <span className="rounded bg-brew-100 px-1.5 py-0.5 text-xs font-medium text-brew-800">
              Matched
            </span>
          )}
          <StatusBadge status={order.status} />
          {order.is_delayed && <DelayedBadge days={order.days_since_created} />}
          {order.missing_tracking && <MissingTrackingBadge />}
        </div>
        <time dateTime={order.created_at} className="text-xs text-ink-500">
          {formatDateTime(order.created_at)}
        </time>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-4">
        <div className="col-span-2">
          <dt className="text-xs text-ink-500">Items</dt>
          <dd className="text-ink-800">{order.items}</dd>
        </div>
        <div>
          <dt className="text-xs text-ink-500">Courier</dt>
          <dd className="text-ink-800">
            {order.courier ?? <span className="text-ink-400">Not assigned</span>}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-ink-500">AWB</dt>
          <dd className="font-mono text-ink-800">
            {order.awb ?? <span className="font-sans text-ink-400">Not available</span>}
          </dd>
        </div>
        <div>
          <dt className="text-xs text-ink-500">Total</dt>
          <dd className="font-medium text-ink-900">{formatINR(order.total)}</dd>
        </div>
        <div>
          <dt className="text-xs text-ink-500">Pincode</dt>
          <dd className="text-ink-800">{order.pincode}</dd>
        </div>
      </dl>
    </article>
  )
}
