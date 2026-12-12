import { useQueryClient } from '@tanstack/react-query'
import {
  BarChart3,
  Bot,
  Coffee,
  LayoutDashboard,
  LogOut,
  Menu,
  PackageSearch,
  Settings,
  TicketCheck,
  X,
} from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'

import { useMe } from '../hooks/queries'
import { cx } from '../utils/cx'
import { clearAllDrafts, countDrafts } from '../utils/drafts'

export const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/orders', label: 'Order Tracking', icon: PackageSearch },
  { to: '/tickets', label: 'Support Tickets', icon: TicketCheck },
  { to: '/brew-buddy', label: 'Brew Buddy', icon: Bot },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/settings', label: 'Settings', icon: Settings, adminOnly: true },
] as const

// Between 768px and 1199px the rail collapses to icons; labels stay available to screen readers.
const collapsedLabel = 'md:max-desk:sr-only'

function Wordmark({ collapsible = false }: { collapsible?: boolean }) {
  return (
    <div className={cx('flex items-center gap-2.5', collapsible && 'md:max-desk:justify-center')}>
      <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-canvas text-espresso">
        <Coffee className="size-5" aria-hidden />
      </span>
      <span className={cx('leading-tight', collapsible && collapsedLabel)}>
        <span className="block font-serif text-lg text-white">Daily Brew</span>
        <span className="block text-xs text-rail-text">Support console</span>
      </span>
    </div>
  )
}

function useSignOut() {
  const me = useMe()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  return () => {
    const drafts = countDrafts()
    if (
      drafts > 0 &&
      !window.confirm(
        `Sign out and discard ${drafts} unsent reply ${drafts === 1 ? 'draft' : 'drafts'} on this device?`,
      )
    ) {
      return
    }
    clearAllDrafts()
    queryClient.clear()
    if (me.data?.logout_url) window.location.assign(me.data.logout_url)
    else navigate('/signed-out')
  }
}

function NavLinks({ collapsible = false, onNavigate }: { collapsible?: boolean; onNavigate?: () => void }) {
  const me = useMe()
  const isAdmin = !me.data || me.data.roles.includes('admin')
  return (
    <ul className="space-y-1">
      {NAV_ITEMS.filter((item) => isAdmin || !('adminOnly' in item)).map(({ to, label, icon: Icon }) => (
        <li key={to}>
          <NavLink
            to={to}
            end={to === '/'}
            onClick={onNavigate}
            title={collapsible ? label : undefined}
            className={({ isActive }) =>
              cx(
                'flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-semibold transition-colors',
                collapsible && 'md:max-desk:justify-center md:max-desk:px-0',
                isActive
                  ? 'bg-canvas text-espresso'
                  : 'text-rail-text hover:bg-espresso-raised hover:text-white',
              )
            }
          >
            <Icon className="size-5 shrink-0" aria-hidden />
            <span className={cx(collapsible && collapsedLabel)}>{label}</span>
          </NavLink>
        </li>
      ))}
    </ul>
  )
}

function SessionFooter({ collapsible = false }: { collapsible?: boolean }) {
  const me = useMe()
  const signOut = useSignOut()
  return (
    <div className="border-t border-espresso-raised pt-3">
      {me.data && (
        <p className={cx('mb-2 px-3 text-xs text-rail-text', collapsible && collapsedLabel)}>
          {me.data.demo ? 'Demo staff session' : me.data.email}
          <br />
          Fictional data only
        </p>
      )}
      <button
        type="button"
        onClick={signOut}
        title={collapsible ? 'Sign out' : undefined}
        className={cx(
          'flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-sm font-semibold text-rail-text hover:bg-espresso-raised hover:text-white',
          collapsible && 'md:max-desk:justify-center md:max-desk:px-0',
        )}
      >
        <LogOut className="size-5 shrink-0" aria-hidden />
        <span className={cx(collapsible && collapsedLabel)}>Sign out</span>
      </button>
    </div>
  )
}

export function AppLayout() {
  const [mobileOpen, setMobileOpen] = useState(false)
  const location = useLocation()
  const menuButton = useRef<HTMLButtonElement>(null)

  useEffect(() => setMobileOpen(false), [location.pathname])

  useEffect(() => {
    if (!mobileOpen) return
    const opener = menuButton.current
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setMobileOpen(false)
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('keydown', onKey)
      opener?.focus()
    }
  }, [mobileOpen])

  return (
    <div className="min-h-screen">
      <a
        href="#main"
        className="sr-only z-50 rounded-lg bg-surface px-4 py-3 font-semibold text-ink focus:not-sr-only focus:fixed focus:left-3 focus:top-3"
      >
        Skip to content
      </a>

      <aside className="on-dark fixed inset-y-0 left-0 z-30 hidden w-16 flex-col gap-6 overflow-y-auto bg-espresso px-2 py-5 md:flex desk:w-56 desk:px-4">
        <Wordmark collapsible />
        <nav aria-label="Main" className="flex-1">
          <NavLinks collapsible />
        </nav>
        <SessionFooter collapsible />
      </aside>

      <header className="on-dark sticky top-0 z-30 flex h-16 items-center justify-between bg-espresso px-4 md:hidden">
        <Wordmark />
        <button
          ref={menuButton}
          type="button"
          className="grid size-11 place-items-center rounded-lg text-rail-text hover:bg-espresso-raised"
          aria-label="Open navigation"
          aria-expanded={mobileOpen}
          aria-controls="mobile-nav"
          onClick={() => setMobileOpen(true)}
        >
          <Menu className="size-6" aria-hidden />
        </button>
      </header>

      {mobileOpen && (
        <div className="fixed inset-0 z-40 md:hidden">
          <div className="absolute inset-0 bg-espresso/50" aria-hidden onClick={() => setMobileOpen(false)} />
          <div
            id="mobile-nav"
            role="dialog"
            aria-modal="true"
            aria-label="Navigation"
            className="on-dark absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col gap-6 overflow-y-auto bg-espresso px-4 py-5"
          >
            <div className="flex items-center justify-between">
              <Wordmark />
              <button
                type="button"
                className="grid size-11 place-items-center rounded-lg text-rail-text hover:bg-espresso-raised"
                aria-label="Close navigation"
                onClick={() => setMobileOpen(false)}
                autoFocus
              >
                <X className="size-6" aria-hidden />
              </button>
            </div>
            <nav aria-label="Mobile" className="flex-1">
              <NavLinks onNavigate={() => setMobileOpen(false)} />
            </nav>
            <SessionFooter />
          </div>
        </div>
      )}

      <main id="main" className="px-4 py-6 sm:px-6 md:ml-16 md:py-8 desk:ml-56 desk:px-10">
        <div className="mx-auto max-w-6xl">
          <Outlet />
        </div>
      </main>
    </div>
  )
}
