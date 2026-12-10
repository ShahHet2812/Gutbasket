import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import App from './App'
import { ApiError, api } from './services/api'
import { health, page, stats } from './test/fixtures'
import { renderWithProviders } from './test/render'

vi.mock('./services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./services/api')>()
  return { ...actual, api: Object.fromEntries(Object.keys(actual.api).map((k) => [k, vi.fn()])) }
})

const mocked = vi.mocked(api)

beforeEach(() => {
  mocked.dashboardStats.mockResolvedValue(stats)
  mocked.delayedOrders.mockResolvedValue(page([]))
  mocked.multipleOpen.mockResolvedValue(page([]))
  mocked.tickets.mockResolvedValue(page([]))
  mocked.brewBuddyHealth.mockResolvedValue(health)
})

describe('Dashboard and navigation', () => {
  it('renders dashboard metrics from the API', async () => {
    renderWithProviders(<App />)
    expect(await screen.findByTestId('stat-Total orders')).toHaveTextContent('1,000')
    expect(screen.getByTestId('stat-Orders requiring attention')).toHaveTextContent('58')
    expect(screen.getByTestId('stat-Customers with multiple open tickets')).toHaveTextContent('19')
    expect(screen.getByText('No delayed shipments')).toBeInTheDocument()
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
    expect(await screen.findByTestId('stat-Total orders')).toBeInTheDocument()
  })

  it('every sidebar link navigates to a real page', async () => {
    mocked.settings.mockResolvedValue({
      app_env: 'test',
      as_of: stats.as_of,
      clock_pinned: true,
      delayed_threshold_days: 7,
      llm_provider: 'mock',
      llm_model: 'm',
      api_key_configured: true,
      retrieval_top_k: 3,
      retrieval_min_score: 3,
      cache_enabled: true,
      kb_entries: 23,
      eval_api_enabled: false,
    })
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
      ['Dashboard', 'Dashboard'],
    ]
    for (const [link, heading] of expected) {
      await user.click(within(nav).getByRole('link', { name: link }))
      expect(await screen.findByRole('heading', { level: 1, name: heading })).toBeInTheDocument()
      expect(within(nav).getByRole('link', { name: link })).toHaveAttribute('aria-current', 'page')
    }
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
  })

  it('quick search sends the user to order tracking', async () => {
    mocked.searchOrders.mockReturnValue(new Promise(() => {}))
    const { user } = renderWithProviders(<App />)
    await user.type(screen.getByLabelText('Quick order search'), 'DB10231{Enter}')
    expect(await screen.findByRole('heading', { level: 1, name: 'Order Tracking' })).toBeInTheDocument()
    expect(mocked.searchOrders).toHaveBeenCalledWith('DB10231', 'auto')
  })
})
