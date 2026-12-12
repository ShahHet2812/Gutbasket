import { cx } from '../utils/cx'
import { AlertCircle, Inbox, Info, Loader2, RotateCw, TriangleAlert } from 'lucide-react'
import type { ButtonHTMLAttributes, HTMLAttributes, ReactNode } from 'react'

import { formatNumber } from '../utils/format'
import { buttonStyles, type ButtonVariant } from './styles'

export function Card({
  children,
  className,
  as: Tag = 'div',
  ...rest
}: HTMLAttributes<HTMLElement> & { as?: 'div' | 'section' | 'article' }) {
  return (
    <Tag className={cx('rounded-xl border border-line bg-surface', className)} {...rest}>
      {children}
    </Tag>
  )
}

export function CardHeader({
  title,
  description,
  action,
  id,
}: {
  title: string
  description?: ReactNode
  action?: ReactNode
  id?: string
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-x-4 gap-y-2 border-b border-line px-4 py-3 sm:px-5">
      <div className="min-w-0">
        <h2 id={id} className="text-lg leading-7 text-ink">
          {title}
        </h2>
        {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
      </div>
      {action}
    </div>
  )
}

export function Button({
  variant = 'primary',
  className,
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: ButtonVariant }) {
  return (
    <button type="button" className={buttonStyles(variant, className)} {...props}>
      {children}
    </button>
  )
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string
  description?: ReactNode
  actions?: ReactNode
}) {
  return (
    <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-2xl leading-tight text-espresso md:text-[1.875rem]">{title}</h1>
        {description && <p className="mt-1 max-w-2xl text-sm text-muted">{description}</p>}
      </div>
      {actions}
    </header>
  )
}

export function LoadingState({ label = 'Loading…' }: { label?: string }) {
  return (
    <div role="status" className="flex items-center justify-center gap-2 py-10 text-sm text-muted">
      <Loader2 className="size-4 animate-spin motion-reduce:animate-none" aria-hidden />
      {label}
    </div>
  )
}

export function EmptyState({
  title,
  description,
  icon,
}: {
  title: string
  description?: ReactNode
  icon?: ReactNode
}) {
  return (
    <div className="flex flex-col items-center justify-center px-6 py-10 text-center">
      <span className="mb-3 rounded-full bg-sunken p-3 text-muted">
        {icon ?? <Inbox className="size-5" aria-hidden />}
      </span>
      <p className="text-sm font-semibold text-ink">{title}</p>
      {description && <p className="mt-1 max-w-sm text-sm text-muted">{description}</p>}
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-error/30 bg-error-soft px-4 py-2 text-sm text-error"
    >
      <span className="flex items-center gap-2">
        <AlertCircle className="size-4 shrink-0" aria-hidden />
        {message}
      </span>
      {onRetry && (
        <Button variant="secondary" onClick={onRetry}>
          <RotateCw className="size-4" aria-hidden /> Retry
        </Button>
      )}
    </div>
  )
}

export function Notice({
  tone = 'info',
  children,
  className,
}: {
  tone?: 'info' | 'warn'
  children: ReactNode
  className?: string
}) {
  const Icon = tone === 'warn' ? TriangleAlert : Info
  return (
    <div
      className={cx(
        'flex items-start gap-2 rounded-lg border px-4 py-3 text-sm',
        tone === 'warn' ? 'border-warn/30 bg-warn-soft text-warn' : 'border-line bg-sunken text-ink',
        className,
      )}
    >
      <Icon className="mt-1 size-4 shrink-0" aria-hidden />
      <div className="min-w-0">{children}</div>
    </div>
  )
}

export function LoadMore({
  shown,
  total,
  hasMore,
  loading,
  onMore,
  noun,
}: {
  shown: number
  total: number
  hasMore: boolean
  loading: boolean
  onMore: () => void
  noun: string
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3 text-sm text-muted">
      <span className="tabular-nums" aria-live="polite">
        Showing {formatNumber(shown)} of {formatNumber(total)} {noun}
      </span>
      {hasMore && (
        <Button variant="secondary" onClick={onMore} disabled={loading}>
          {loading ? 'Loading…' : 'Show more'}
        </Button>
      )}
    </div>
  )
}
