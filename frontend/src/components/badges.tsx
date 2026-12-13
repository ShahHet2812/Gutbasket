import {
  CheckCircle2,
  CircleHelp,
  Clock,
  Package,
  RotateCcw,
  TriangleAlert,
  Truck,
  Users,
} from 'lucide-react'
import type { ReactNode } from 'react'

import type { Order } from '../types/api'
import { cx } from '../utils/cx'
import { plural } from '../utils/format'

const base =
  'inline-flex max-w-full items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold text-balance ring-1 ring-inset [&>svg]:shrink-0'
const neutral = 'bg-sunken text-ink ring-line'

const STATUS: Record<string, { label: string; className: string; icon: ReactNode }> = {
  packed: { label: 'Packed', className: neutral, icon: <Package className="size-3.5" aria-hidden /> },
  shipped: {
    label: 'Shipped',
    className: 'bg-surface text-ink ring-line-strong',
    icon: <Truck className="size-3.5" aria-hidden />,
  },
  delivered: {
    label: 'Delivered',
    className: 'bg-primary-soft text-primary-strong ring-primary/30',
    icon: <CheckCircle2 className="size-3.5" aria-hidden />,
  },
  returned: { label: 'Returned', className: neutral, icon: <RotateCcw className="size-3.5" aria-hidden /> },
}

export function StatusBadge({ status }: { status: string }) {
  const s = STATUS[status] ?? { label: status.replace(/_/g, ' '), className: neutral, icon: null }
  return (
    <span className={cx(base, s.className)}>
      {s.icon}
      <span>{s.label}</span>
    </span>
  )
}

/** Transit state for shipped orders; nothing for orders that are not in transit. */
export function DelayBadge({ order }: { order: Order }) {
  if (order.delay_state === 'delayed') {
    return (
      <span className={cx(base, 'bg-error-soft text-error ring-error/30')}>
        <TriangleAlert className="size-3.5" aria-hidden />
        Delayed · dispatched {plural(order.days_since_shipped ?? 0, 'day')} ago
      </span>
    )
  }
  if (order.delay_state === 'dispatch_unknown') {
    return (
      <>
        <span className={cx(base, 'bg-warn-soft text-warn ring-warn/30')}>
          <CircleHelp className="size-3.5" aria-hidden />
          Dispatch date unavailable
        </span>
        {order.is_delay_estimated && (
          <span className="text-xs font-semibold text-warn">
            <span>Estimated delay — verify dispatch</span>
            <span className="block font-normal">Based on order date only</span>
          </span>
        )}
      </>
    )
  }
  if (order.delay_state === 'in_transit') {
    return (
      <span className={cx(base, neutral)}>
        <Clock className="size-3.5" aria-hidden />
        In transit · {plural(order.days_since_shipped ?? 0, 'day')}
      </span>
    )
  }
  return null
}

export function MissingTrackingBadge() {
  return (
    <span className={cx(base, 'bg-warn-soft text-warn ring-warn/30')}>
      <TriangleAlert className="size-3.5" aria-hidden />
      Tracking missing
    </span>
  )
}

export function MultiTicketBadge({ count }: { count: number }) {
  return (
    <span className={cx(base, 'bg-accent-soft text-accent ring-accent/30')}>
      <Users className="size-3.5" aria-hidden />
      {count} open tickets
    </span>
  )
}

export function Pill({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cx(base, neutral, className)}>{children}</span>
}
