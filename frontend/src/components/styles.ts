import { cx } from '../utils/cx'

export type ButtonVariant = 'primary' | 'secondary' | 'ghost'

export const buttonStyles = (variant: ButtonVariant = 'primary', className?: string) =>
  cx(
    'inline-flex min-h-11 items-center justify-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors disabled:cursor-not-allowed',
    variant === 'primary' && 'bg-primary text-white hover:bg-primary-strong disabled:bg-line-strong',
    variant === 'secondary' &&
      'border border-line-strong bg-surface text-ink hover:bg-sunken disabled:border-line disabled:text-muted',
    variant === 'ghost' && 'text-ink hover:bg-sunken disabled:text-muted',
    className,
  )

export const inputStyles =
  'min-h-11 w-full min-w-0 rounded-lg border border-line-strong bg-surface px-3 text-sm text-ink placeholder:text-muted'
