import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError, api } from '../services/api'
import { emptySearch, page, searchResult } from '../test/fixtures'
import { renderWithProviders } from '../test/render'
import { OrdersPage } from './OrdersPage'

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>()
  return { ...actual, api: { ...actual.api, searchOrders: vi.fn(), delayedOrders: vi.fn() } }
})
const mocked = vi.mocked(api)

beforeEach(() => {
  mocked.delayedOrders.mockResolvedValue(page([]))
})

const input = () => screen.getByLabelText('Phone, order ID or AWB')
const searchButton = () => screen.getByRole('button', { name: 'Search' })

describe('OrdersPage', () => {
  it('accepts input in the search box', async () => {
    const { user } = renderWithProviders(<OrdersPage />, { route: '/orders' })
    await user.type(input(), '9876500011')
    expect(input()).toHaveValue('9876500011')
  })

  it('phone search shows all customer orders newest first', async () => {
    mocked.searchOrders.mockResolvedValue(searchResult())
    const { user } = renderWithProviders(<OrdersPage />, { route: '/orders' })
    await user.type(input(), '9876500011')
    await user.click(searchButton())
    expect(await screen.findByRole('heading', { name: 'Asha R' })).toBeInTheDocument()
    const cards = screen.getAllByTestId('order-card')
    expect(cards.map((c) => within(c).getByRole('heading').textContent)).toEqual(['DB10233', 'DB10231'])
    expect(mocked.searchOrders).toHaveBeenCalledWith('9876500011', 'auto')
    expect(screen.getByText('2 open tickets')).toBeInTheDocument()
  })

  it('order ID search shows the whole history and marks the match', async () => {
    mocked.searchOrders.mockResolvedValue(
      searchResult({ search_type: 'order_id', matched_order_id: 'DB10231' }),
    )
    const { user } = renderWithProviders(<OrdersPage />, { route: '/orders' })
    await user.selectOptions(screen.getByLabelText('Search by'), 'order_id')
    await user.type(input(), 'db10231')
    await user.click(searchButton())
    const matched = await screen.findByRole('article', { name: 'Order DB10231' })
    expect(within(matched).getByText('Matched')).toBeInTheDocument()
    expect(within(matched).getByText(/Delayed · ordered 7 days ago/)).toBeInTheDocument()
    expect(screen.getAllByTestId('order-card')).toHaveLength(2)
    expect(mocked.searchOrders).toHaveBeenCalledWith('db10231', 'order_id')
  })

  it('AWB search works from the URL', async () => {
    mocked.searchOrders.mockResolvedValue(searchResult({ search_type: 'awb', matched_order_id: 'DB10231' }))
    renderWithProviders(<OrdersPage />, { route: '/orders?q=DL883201&type=awb' })
    expect(await screen.findByRole('article', { name: 'Order DB10231' })).toBeInTheDocument()
    expect(mocked.searchOrders).toHaveBeenCalledWith('DL883201', 'awb')
    expect(screen.getByText('DL883201')).toBeInTheDocument()
  })

  it('shows an empty state when nothing matches', async () => {
    mocked.searchOrders.mockResolvedValue(emptySearch)
    renderWithProviders(<OrdersPage />, { route: '/orders?q=DB99999' })
    expect(await screen.findByText('No orders found for order id DB99999.')).toBeInTheDocument()
  })

  it('shows a loading state while searching', async () => {
    mocked.searchOrders.mockReturnValue(new Promise(() => {}))
    renderWithProviders(<OrdersPage />, { route: '/orders?q=9876500011' })
    expect(await screen.findByText('Searching orders…')).toBeInTheDocument()
  })

  it('shows API validation errors', async () => {
    mocked.searchOrders.mockRejectedValue(new ApiError(422, 'invalid_input', "'abc!' is not valid."))
    renderWithProviders(<OrdersPage />, { route: '/orders?q=abc!' })
    expect(await screen.findByRole('alert')).toHaveTextContent("'abc!' is not valid.")
  })

  it('validates short input before calling the API', async () => {
    const { user } = renderWithProviders(<OrdersPage />, { route: '/orders' })
    await user.type(input(), 'ab')
    await user.click(searchButton())
    expect(screen.getByRole('alert')).toHaveTextContent('at least 3 characters')
    expect(input()).toHaveAttribute('aria-invalid', 'true')
    expect(mocked.searchOrders).not.toHaveBeenCalled()
  })

  it('submits with the Enter key', async () => {
    mocked.searchOrders.mockResolvedValue(searchResult())
    const { user } = renderWithProviders(<OrdersPage />, { route: '/orders' })
    await user.type(input(), '9876500011{Enter}')
    expect(await screen.findByRole('heading', { name: 'Asha R' })).toBeInTheDocument()
  })

  it('shows delayed shipments when no search is active', async () => {
    mocked.delayedOrders.mockResolvedValue(page([searchResult().orders[1]]))
    renderWithProviders(<OrdersPage />, { route: '/orders' })
    expect(await screen.findByRole('article', { name: 'Order DB10231' })).toBeInTheDocument()
  })
})
