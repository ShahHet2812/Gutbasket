import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError, api } from '../services/api'
import { cursorPage, delayedOrder, emptySearch, order, searchResult } from '../test/fixtures'
import { renderWithProviders } from '../test/render'
import { OrdersPage } from './OrdersPage'

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>()
  return { ...actual, api: { ...actual.api, searchOrders: vi.fn(), flaggedOrders: vi.fn() } }
})
const mocked = vi.mocked(api)

beforeEach(() => {
  mocked.flaggedOrders.mockResolvedValue(cursorPage([]))
})

const input = () => screen.getByLabelText('Phone, order ID or AWB')
const searchButton = () => screen.getByRole('button', { name: 'Search' })

describe('OrdersPage search', () => {
  it('phone search shows the customer timeline newest first with the latest order labelled', async () => {
    mocked.searchOrders.mockResolvedValue(searchResult())
    const { user } = renderWithProviders(<OrdersPage />, { route: '/orders' })
    await user.type(input(), '9876500011')
    await user.click(searchButton())
    expect(await screen.findByRole('heading', { name: 'Asha R' })).toBeInTheDocument()
    const cards = screen.getAllByTestId('order-card')
    expect(cards.map((c) => within(c).getByRole('heading').textContent)).toEqual(['DB10233', 'DB10231'])
    expect(within(cards[0]).getByText('Latest')).toBeInTheDocument()
    expect(within(cards[1]).queryByText('Latest')).not.toBeInTheDocument()
    expect(screen.queryByText('Matched')).not.toBeInTheDocument()
    expect(mocked.searchOrders).toHaveBeenCalledWith('9876500011', 'auto', undefined)
    expect(screen.getByText('2 open tickets')).toBeInTheDocument()
  })

  it('order ID search marks the match separately from the latest order', async () => {
    mocked.searchOrders.mockResolvedValue(
      searchResult({ search_type: 'order_id', matched_order_id: 'DB10231' }),
    )
    const { user } = renderWithProviders(<OrdersPage />, { route: '/orders' })
    await user.selectOptions(screen.getByLabelText('Search by'), 'order_id')
    await user.type(input(), 'db10231')
    await user.click(searchButton())
    const matched = await screen.findByRole('article', { name: 'Order DB10231' })
    expect(within(matched).getByText('Matched')).toBeInTheDocument()
    expect(within(matched).queryByText('Latest')).not.toBeInTheDocument()
    expect(within(matched).getByText('Delayed · dispatched 8 days ago')).toBeInTheDocument()
    expect(within(matched).getByText('19 Nov 2026')).toBeInTheDocument()
    expect(mocked.searchOrders).toHaveBeenCalledWith('db10231', 'order_id', undefined)
  })

  it('distinguishes delayed, in-transit and unknown-dispatch states', async () => {
    mocked.searchOrders.mockResolvedValue(
      searchResult({
        orders: [
          order({
            order_id: 'DB1',
            status: 'shipped',
            delay_state: 'dispatch_unknown',
            courier: 'X',
            awb: 'A1',
          }),
          order({
            order_id: 'DB2',
            status: 'shipped',
            delay_state: 'in_transit',
            shipped_at: '2026-11-25T10:00:00+05:30',
            days_since_shipped: 2,
          }),
          order({
            order_id: 'DB4',
            status: 'shipped',
            delay_state: 'dispatch_unknown',
            is_delay_estimated: true,
          }),
          delayedOrder,
          order({ order_id: 'DB3', status: 'delivered', shipped_at: '2026-11-01T10:00:00+05:30' }),
        ],
        latest_order_id: 'DB1',
      }),
    )
    renderWithProviders(<OrdersPage />, { route: '/orders?q=9876500011' })
    const card = async (id: string) => screen.findByRole('article', { name: `Order ${id}` })
    expect(within(await card('DB1')).getByText('Dispatch date unavailable')).toBeInTheDocument()
    expect(within(await card('DB1')).getByText('Not recorded')).toBeInTheDocument()
    expect(within(await card('DB1')).queryByText(/Estimated delay/)).not.toBeInTheDocument()
    expect(within(await card('DB4')).getByText('Estimated delay — verify dispatch')).toBeInTheDocument()
    expect(within(await card('DB4')).getByText('Based on order date only')).toBeInTheDocument()
    expect(within(await card('DB2')).getByText('In transit · 2 days')).toBeInTheDocument()
    expect(within(await card('DB10231')).getByText(/^Delayed/)).toBeInTheDocument()
    expect(within(await card('DB3')).queryByText(/Delayed|In transit/)).not.toBeInTheDocument()
  })

  it('asks the agent to choose when several customers share an AWB', async () => {
    mocked.searchOrders.mockResolvedValue({
      ...emptySearch,
      query: 'EE424242',
      search_type: 'awb',
      ambiguous: true,
      message: null,
      candidates: [
        {
          order_id: 'DB20012',
          customer_name: 'Shared One',
          phone_last4: '2121',
          created_at: '2026-11-17T18:00:00+05:30',
          status: 'delivered',
          courier: 'Ecom Express',
        },
        {
          order_id: 'DB20013',
          customer_name: 'Shared Two',
          phone_last4: '3131',
          created_at: '2026-11-24T18:00:00+05:30',
          status: 'shipped',
          courier: 'Ecom Express',
        },
      ],
    })
    renderWithProviders(<OrdersPage />, { route: '/orders?q=EE424242&type=awb' })
    expect(
      await screen.findByRole('heading', { name: 'Several customers share this AWB' }),
    ).toBeInTheDocument()
    const choice = screen.getByRole('link', { name: /DB20013/ })
    expect(choice).toHaveTextContent('phone ending 3131')
    expect(choice).toHaveAttribute('href', '/orders?q=DB20013&type=order_id')
    expect(screen.queryByTestId('order-card')).not.toBeInTheDocument()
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
})

describe('OrdersPage exception lists', () => {
  it('shows delayed shipments by default and loads more with the cursor', async () => {
    mocked.flaggedOrders
      .mockResolvedValueOnce(cursorPage([delayedOrder], 'cursor-2', 2))
      .mockResolvedValueOnce(cursorPage([order({ order_id: 'DB10299' })], null, 2))
    const { user } = renderWithProviders(<OrdersPage />, { route: '/orders' })
    expect(await screen.findByRole('article', { name: 'Order DB10231' })).toBeInTheDocument()
    expect(screen.getByText('Showing 1 of 2 orders')).toBeInTheDocument()
    expect(mocked.flaggedOrders).toHaveBeenCalledWith('delayed', undefined, 10)

    await user.click(screen.getByRole('button', { name: 'Show more' }))
    expect(await screen.findByRole('article', { name: 'Order DB10299' })).toBeInTheDocument()
    expect(mocked.flaggedOrders).toHaveBeenLastCalledWith('delayed', 'cursor-2', 10)
    expect(screen.queryByRole('button', { name: 'Show more' })).not.toBeInTheDocument()
  })

  it('opens the list named in the URL and switches lists', async () => {
    const { user } = renderWithProviders(<OrdersPage />, { route: '/orders?view=dispatch-unknown' })
    expect(screen.getByRole('button', { name: 'Dispatch date unavailable' })).toHaveAttribute(
      'aria-pressed',
      'true',
    )
    expect(await screen.findByText('Every shipped order has a dispatch date')).toBeInTheDocument()
    expect(mocked.flaggedOrders).toHaveBeenCalledWith('dispatch-unknown', undefined, 10)

    await user.click(screen.getByRole('button', { name: 'Missing tracking' }))
    expect(await screen.findByText('Every shipped order has tracking')).toBeInTheDocument()
    expect(mocked.flaggedOrders).toHaveBeenLastCalledWith('missing-tracking', undefined, 10)
  })
})

it('previews an older match and folds it into the timeline without duplicates', async () => {
  const match = searchResult({ search_type: 'order_id', matched_order_id: 'DB10231' })
  mocked.searchOrders
    .mockResolvedValueOnce({
      ...match,
      orders: [match.orders[0]],
      matched_order: match.orders[1],
      next_cursor: 'older',
    })
    .mockResolvedValueOnce({ ...match, orders: [match.orders[1]] })
  const { user } = renderWithProviders(<OrdersPage />, { route: '/orders?q=DB10231&type=order_id' })
  expect(await screen.findByText('Matched')).toBeInTheDocument()
  const history = screen.getByTestId('order-history')
  expect(within(history).getAllByTestId('order-card')).toHaveLength(1)
  await user.click(screen.getByRole('button', { name: 'Show more' }))
  expect(await within(history).findByText('Matched')).toBeInTheDocument()
  expect(screen.getAllByTestId('order-card')).toHaveLength(2)
  expect(mocked.searchOrders).toHaveBeenLastCalledWith('DB10231', 'order_id', 'older')
})
