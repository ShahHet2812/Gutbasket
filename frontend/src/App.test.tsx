import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import App from './App'
import { ApiError, api } from './services/api'
import { cursorPage, delayedOrder, health, me, page, settings, stats } from './test/fixtures'
import { renderWithProviders } from './test/render'
import { countDrafts, writeDraft } from './utils/drafts'

vi.mock('./services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./services/api')>()
  return { ...actual, api: Object.fromEntries(Object.keys(actual.api).map((k) => [k, vi.fn()])) }
})

const mocked = vi.mocked(api)

beforeEach(() => {
  sessionStorage.clear()
  mocked.me.mockResolvedValue(me)
  mocked.dashboardStats.mockResolvedValue(stats)
  mocked.flaggedOrders.mockResolvedValue(cursorPage([]))
  mocked.multipleOpen.mockResolvedValue(page([]))
  mocked.tickets.mockResolvedValue(cursorPage([]))
  mocked.brewBuddyHealth.mockResolvedValue(health)
})

describe('Dashboard', () => {
  it('asks what needs attention and shows real counts linking to their lists', async () => {
    renderWithProviders(<App />)
    expect(screen.getByRole('heading', { level: 1, name: 'What needs attention?' })).toBeInTheDocument()
    expect(await screen.findByTestId('stat-Delayed shipments')).toHaveTextContent('41')
    expect(screen.getByTestId('stat-Dispatch date unavailable')).toHaveTextContent('4')
    expect(screen.getByTestId('stat-Customers with multiple open tickets')).toHaveTextContent('19')
    expect(screen.getByRole('link', { name: /Delayed shipments/ })).toHaveAttribute(
      'href',
      '/orders?view=delayed',
    )
    expect(screen.getByRole('link', { name: /Shipped without tracking/ })).toHaveAttribute(
      'href',
      '/orders?view=missing-tracking',
    )
    expect(screen.getByText(/Snapshot as of/)).toHaveTextContent('27 Nov')
    expect(screen.getByText('No delayed shipments')).toBeInTheDocument()
  })

  it('lists the longest-delayed orders in the exception queue', async () => {
    mocked.flaggedOrders.mockResolvedValue(cursorPage([delayedOrder], 'next', 41))
    renderWithProviders(<App />)
    const list = await screen.findByTestId('delayed-list')
    expect(list).toHaveTextContent('DB10231')
    expect(list).toHaveTextContent('Delayed · dispatched 8 days ago')
    expect(screen.getByRole('link', { name: 'All 41' })).toHaveAttribute('href', '/orders?view=delayed')
    expect(mocked.flaggedOrders).toHaveBeenCalledWith('delayed', undefined, 5)
  })

  it('shows a loading state while metrics load', () => {
    mocked.dashboardStats.mockReturnValue(new Promise(() => {}))
    renderWithProviders(<App />)
    expect(screen.getByText('Loading metrics…')).toBeInTheDocument()
  })

  it('shows an error state with retry when the API fails', async () => {
    mocked.dashboardStats.mockRejectedValueOnce(new ApiError(0, 'network_error', 'Cannot reach the server.'))
    const { user } = renderWithProviders(<App />)
    expect(await screen.findByRole('alert')).toHaveTextContent('Cannot reach the server.')
    await user.click(screen.getByRole('button', { name: /retry/i }))
    expect(await screen.findByTestId('stat-Delayed shipments')).toBeInTheDocument()
  })

  it('quick search sends the user to order tracking', async () => {
    mocked.searchOrders.mockReturnValue(new Promise(() => {}))
    const { user } = renderWithProviders(<App />)
    await user.type(screen.getByLabelText('Quick order search'), 'DB10231{Enter}')
    expect(await screen.findByRole('heading', { level: 1, name: 'Order Tracking' })).toBeInTheDocument()
    expect(mocked.searchOrders).toHaveBeenCalledWith('DB10231', 'auto', undefined)
  })
})

describe('Navigation and session', () => {
  it('every sidebar link navigates to a real page', async () => {
    mocked.settings.mockResolvedValue(settings)
    mocked.analytics.mockResolvedValue({
      as_of: stats.as_of,
      status_breakdown: [],
      courier_breakdown: [],
      ticket_channels: [],
      daily_orders: [],
      revenue_excluding_returns: 0,
    })
    mocked.evaluationResults.mockRejectedValue(new ApiError(404, 'not_found', 'none'))
    const { user } = renderWithProviders(<App />)
    const nav = screen.getByRole('navigation', { name: 'Main' })
    const expected: [string, string][] = [
      ['Order Tracking', 'Order Tracking'],
      ['Support Tickets', 'Support Tickets'],
      ['Brew Buddy', 'Brew Buddy'],
      ['Analytics', 'Analytics'],
      ['Settings', 'Settings'],
      ['Dashboard', 'What needs attention?'],
    ]
    for (const [link, heading] of expected) {
      await user.click(within(nav).getByRole('link', { name: link }))
      expect(await screen.findByRole('heading', { level: 1, name: heading })).toBeInTheDocument()
      expect(within(nav).getByRole('link', { name: link })).toHaveAttribute('aria-current', 'page')
    }
  })

  it('hides Settings from agents without the admin role', async () => {
    mocked.me.mockResolvedValue({ ...me, roles: ['agent'], demo: false })
    renderWithProviders(<App />)
    const nav = screen.getByRole('navigation', { name: 'Main' })
    await screen.findByText(/demo\.agent@dailybrew\.example/)
    expect(within(nav).queryByRole('link', { name: 'Settings' })).not.toBeInTheDocument()
    expect(within(nav).getByRole('link', { name: 'Analytics' })).toBeInTheDocument()
  })

  it('mobile drawer opens, navigates and closes on Escape', async () => {
    const { user } = renderWithProviders(<App />)
    await user.click(screen.getByRole('button', { name: 'Open navigation' }))
    const dialog = screen.getByRole('dialog', { name: 'Navigation' })
    await user.click(within(dialog).getByRole('link', { name: 'Support Tickets' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(await screen.findByRole('heading', { level: 1, name: 'Support Tickets' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Open navigation' }))
    await user.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Open navigation' })).toHaveFocus()
  })

  it('sign-out warns about unsent drafts and clears them', async () => {
    writeDraft('T501', { text: 'edited', base: 'original' })
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValueOnce(true)
    const { user } = renderWithProviders(<App />)
    const nav = screen.getByRole('complementary')
    const signOut = within(nav).getByRole('button', { name: 'Sign out' })

    await user.click(signOut)
    expect(confirm).toHaveBeenLastCalledWith(expect.stringContaining('discard 1 unsent reply draft'))
    expect(countDrafts()).toBe(1)

    await user.click(signOut)
    expect(countDrafts()).toBe(0)
    expect(await screen.findByRole('heading', { level: 1, name: 'Signed out' })).toBeInTheDocument()
  })
})

it('requires an explicit provider check before an admin can settle a reservation', async () => {
  mocked.settings.mockResolvedValue({
    ...settings,
    app_env: 'production',
    auth_mode: 'gateway',
    llm_provider: 'gemini',
  })
  mocked.holds
    .mockResolvedValueOnce([{ id: 'hold1', reserved_at: stats.as_of, reserved_inr: 0.08 }])
    .mockResolvedValue([])
  mocked.reconcile.mockResolvedValue({ id: 'hold1', actual_inr: 0 })
  const { user } = renderWithProviders(<App />, { route: '/settings' })
  const charge = await screen.findByRole('spinbutton')
  expect(screen.queryByText('Reload sample data')).not.toBeInTheDocument()
  const submit = screen.getByRole('button', { name: 'Record charge' })
  expect(submit).toBeDisabled()
  await user.type(charge, '0')
  expect(submit).toBeDisabled()
  await user.click(screen.getByRole('checkbox'))
  await user.click(submit)
  expect(mocked.reconcile).toHaveBeenCalledWith({ id: 'hold1', actual: 0 }, expect.anything())
  expect(await screen.findByText('No reservations need review.')).toBeVisible()
  expect(screen.getByText('Provider charge recorded.')).toBeVisible()
})
