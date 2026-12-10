import { AlertTriangle, CheckCircle2, Package, RotateCcw, Truck, Users } from 'lucide-react'
import type { ReactNode } from 'react'

import { cx } from '../utils/cx'

const STATUS: Record<string, { label: string; className: string; icon: ReactNode }> = {
  packed: {
    label: 'Packed',
    className: 'bg-amber-50 text-amber-800 ring-amber-200',
    icon: <Package className="size-3.5" aria-hidden />,
  },
  shipped: {
    label: 'Shipped',
    className: 'bg-sky-50 text-sky-800 ring-sky-200',
    icon: <Truck className="size-3.5" aria-hidden />,
  },
  delivered: {
    label: 'Delivered',
    className: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
    icon: <CheckCircle2 className="size-3.5" aria-hidden />,
  },
  returned: {
    label: 'Returned',
    className: 'bg-ink-100 text-ink-700 ring-ink-200',
    icon: <RotateCcw className="size-3.5" aria-hidden />,
  },
}

const base = 'inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset'

export function StatusBadge({ status }: { status: string }) {
  const s = STATUS[status] ?? {
    label: status.replace(/_/g, ' '),
    className: 'bg-ink-100 text-ink-700 ring-ink-200',
    icon: null,
  }
  return (
    <span className={cx(base, s.className)}>
      {s.icon}
      <span>{s.label}</span>
    </span>
  )
}

export function DelayedBadge({ days }: { days: number }) {
  return (
    <span
      className={cx(base, 'bg-red-50 text-red-700 ring-red-200')}
      title="Shipped more than 7 days ago and not yet delivered"
    >
      <AlertTriangle className="size-3.5" aria-hidden />
      Delayed · ordered {days} days ago
    </span>
  )
}

export function MissingTrackingBadge() {
  return (
    <span className={cx(base, 'bg-orange-50 text-orange-800 ring-orange-200')}>
      <AlertTriangle className="size-3.5" aria-hidden />
      Tracking missing
    </span>
  )
}

export function MultiTicketBadge({ count }: { count: number }) {
  return (
    <span className={cx(base, 'bg-violet-50 text-violet-800 ring-violet-200')}>
      <Users className="size-3.5" aria-hidden />
      {count} open tickets
    </span>
  )
}

export function Pill({ children, className }: { children: ReactNode; className?: string }) {
  return <span className={cx(base, 'bg-ink-50 text-ink-600 ring-ink-200', className)}>{children}</span>
}
