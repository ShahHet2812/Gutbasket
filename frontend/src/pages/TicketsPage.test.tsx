import { screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { api } from '../services/api'
import { page, reply, ticket } from '../test/fixtures'
import { renderWithProviders } from '../test/render'
import { TicketsPage } from './TicketsPage'

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>()
  return {
    ...actual,
    api: { ...actual.api, tickets: vi.fn(), ticket: vi.fn(), suggestedReply: vi.fn() },
  }
})
const mocked = vi.mocked(api)

beforeEach(() => {
  mocked.tickets.mockResolvedValue(page([ticket]))
  mocked.ticket.mockResolvedValue(ticket)
  mocked.suggestedReply.mockResolvedValue(reply)
})

describe('TicketsPage', () => {
  it('renders the ticket list with customer, channel and flag', async () => {
    renderWithProviders(<TicketsPage />, { route: '/tickets' })
    const item = await screen.findByTestId('ticket-item')
    expect(item).toHaveTextContent('Asha R')
    expect(item).toHaveTextContent('where is my order??')
    expect(item).toHaveTextContent('Whatsapp')
    expect(item).toHaveTextContent('2 open tickets')
    expect(mocked.tickets).toHaveBeenCalledWith('open', 1)
  })

  it('selecting a ticket shows latest order and an editable suggested reply', async () => {
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets' })
    await user.click(await screen.findByTestId('ticket-item'))
    const editor = await screen.findByLabelText('Suggested reply (editable)')
    expect(editor).toHaveValue(reply.reply)
    expect(screen.getByRole('article', { name: 'Order DB10233' })).toBeInTheDocument()

    await user.clear(editor)
    await user.type(editor, 'Custom reply for Asha')
    expect(editor).toHaveValue('Custom reply for Asha')
    expect(screen.getByText('Edited')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: /reset to suggestion/i }))
    expect(editor).toHaveValue(reply.reply)
  })

  it('copy button writes the edited reply to the clipboard', async () => {
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets?ticket=T501' })
    const writeText = vi.spyOn(navigator.clipboard, 'writeText').mockResolvedValue()
    const editor = await screen.findByLabelText('Suggested reply (editable)')
    await user.type(editor, ' See you soon!')
    await user.click(screen.getByRole('button', { name: /copy reply/i }))
    expect(writeText).toHaveBeenCalledWith(`${reply.reply} See you soon!`)
    expect(await screen.findByText('Reply copied to clipboard.')).toBeInTheDocument()
  })

  it('tells the agent when the clipboard is unavailable', async () => {
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets?ticket=T501' })
    vi.spyOn(navigator.clipboard, 'writeText').mockRejectedValue(new Error('denied'))
    await user.click(await screen.findByRole('button', { name: /copy reply/i }))
    expect(await screen.findByText(/Couldn't access the clipboard/)).toBeInTheDocument()
  })

  it('shows reply warnings for missing tracking', async () => {
    mocked.suggestedReply.mockResolvedValue({
      ...reply,
      reply_type: 'shipped_missing_tracking',
      warnings: ['AWB number is missing for this shipment. Check with the courier before sending.'],
    })
    renderWithProviders(<TicketsPage />, { route: '/tickets?ticket=T501' })
    expect(await screen.findByText(/AWB number is missing/)).toBeInTheDocument()
  })

  it('handles a customer with no orders', async () => {
    mocked.ticket.mockResolvedValue({ ...ticket, customer_name: null, latest_order: null })
    renderWithProviders(<TicketsPage />, { route: '/tickets?ticket=T501' })
    expect(await screen.findByText('No orders on file for this number')).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Unknown customer' })).toBeInTheDocument()
  })

  it('status filter is keyboard accessible', async () => {
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets' })
    await screen.findByTestId('ticket-item')
    const closed = screen.getByRole('button', { name: 'Closed' })
    closed.focus()
    await user.keyboard('{Enter}')
    expect(closed).toHaveAttribute('aria-pressed', 'true')
    expect(mocked.tickets).toHaveBeenLastCalledWith('closed', 1)
  })
})
