import { screen } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { api } from '../services/api'
import { cursorPage, reply, ticket } from '../test/fixtures'
import { renderWithProviders } from '../test/render'
import { readDraft } from '../utils/drafts'
import { TicketsPage } from './TicketsPage'

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>()
  return {
    ...actual,
    api: { ...actual.api, tickets: vi.fn(), ticket: vi.fn(), suggestedReply: vi.fn() },
  }
})
const mocked = vi.mocked(api)

const second = { ...ticket, ticket_id: 'T502', customer_name: 'Rohit K', has_multiple_open_tickets: false }
const secondReply = { ...reply, ticket_id: 'T502', reply: 'Hi Rohit, your order was delivered.' }

beforeEach(() => {
  sessionStorage.clear()
  mocked.tickets.mockResolvedValue(cursorPage([ticket, second]))
  mocked.ticket.mockImplementation(async (id) => (id === 'T502' ? second : ticket))
  mocked.suggestedReply.mockImplementation(async (id) => (id === 'T502' ? secondReply : reply))
})

const editor = () => screen.findByLabelText('Suggested reply (editable)')

describe('Ticket queue', () => {
  it('renders the queue with customer, channel and repeat flag', async () => {
    renderWithProviders(<TicketsPage />, { route: '/tickets' })
    const [item] = await screen.findAllByTestId('ticket-item')
    expect(item).toHaveTextContent('Asha R')
    expect(item).toHaveTextContent('where is my order??')
    expect(item).toHaveTextContent('Whatsapp')
    expect(item).toHaveTextContent('2 open tickets')
    expect(mocked.tickets).toHaveBeenCalledWith('open', { cursor: undefined, phone: undefined })
  })

  it('status filter is keyboard accessible', async () => {
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets' })
    await screen.findAllByTestId('ticket-item')
    const closed = screen.getByRole('button', { name: 'Closed' })
    closed.focus()
    await user.keyboard('{Enter}')
    expect(closed).toHaveAttribute('aria-pressed', 'true')
    expect(mocked.tickets).toHaveBeenLastCalledWith('closed', { cursor: undefined, phone: undefined })
  })

  it('filters by customer phone from the URL and can clear it', async () => {
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets?phone=9876500011' })
    expect(await screen.findByText('Customer 98765 00011')).toBeInTheDocument()
    expect(mocked.tickets).toHaveBeenCalledWith('open', { cursor: undefined, phone: '9876500011' })
    await user.click(screen.getByRole('button', { name: 'Show all customers' }))
    expect(mocked.tickets).toHaveBeenLastCalledWith('open', { cursor: undefined, phone: undefined })
  })

  it('loads more tickets with the cursor', async () => {
    mocked.tickets
      .mockResolvedValueOnce(cursorPage([ticket], 'c2', 2))
      .mockResolvedValueOnce(cursorPage([second], null, 2))
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets' })
    await screen.findByText('Showing 1 of 2 tickets')
    await user.click(screen.getByRole('button', { name: 'Show more' }))
    expect(await screen.findByText('Rohit K')).toBeInTheDocument()
    expect(mocked.tickets).toHaveBeenLastCalledWith('open', { cursor: 'c2', phone: undefined })
  })
})

describe('Reading pane and reply', () => {
  it('selecting a ticket shows the latest order and an editable reply, with no Send button', async () => {
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets' })
    await user.click((await screen.findAllByTestId('ticket-item'))[0])
    expect(await editor()).toHaveValue(reply.reply)
    expect(screen.getByRole('article', { name: 'Order DB10233' })).toHaveTextContent('Latest')
    expect(screen.queryByRole('button', { name: /send/i })).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Copy reply' })).toBeEnabled()
  })

  it('keeps a draft per ticket across remounts (refresh) and between tickets', async () => {
    const first = renderWithProviders(<TicketsPage />, { route: '/tickets?ticket=T501' })
    await first.user.type(await editor(), ' See you soon!')
    expect(screen.getByText(/Edited · draft saved/)).toBeInTheDocument()
    expect(readDraft('T501')?.text).toBe(`${reply.reply} See you soon!`)

    await first.user.click(screen.getByText('Rohit K'))
    expect(await editor()).toHaveValue(secondReply.reply)
    first.unmount()

    renderWithProviders(<TicketsPage />, { route: '/tickets?ticket=T501' })
    expect(await editor()).toHaveValue(`${reply.reply} See you soon!`)
    expect(readDraft('T502')).toBeNull()
  })

  it('warns before discarding edits on reset', async () => {
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets?ticket=T501' })
    const box = await editor()
    await user.clear(box)
    await user.type(box, 'Custom reply for Asha')

    await user.click(screen.getByRole('button', { name: 'Reset to suggestion' }))
    expect(screen.getByRole('group', { name: 'Discard your edits?' })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'Keep editing' }))
    expect(box).toHaveValue('Custom reply for Asha')

    await user.click(screen.getByRole('button', { name: 'Reset to suggestion' }))
    await user.click(screen.getByRole('button', { name: 'Discard edits' }))
    expect(box).toHaveValue(reply.reply)
    expect(readDraft('T501')).toBeNull()
  })

  it('flags a draft started from an older suggestion', async () => {
    sessionStorage.setItem(
      'daily-brew:reply-draft:T501',
      JSON.stringify({ text: 'My older draft', base: 'Hi Asha, your order is packed.' }),
    )
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets?ticket=T501' })
    const box = await editor()
    expect(box).toHaveValue('My older draft')
    expect(screen.getByText(/The order changed after this draft was started/)).toBeInTheDocument()

    // After discarding, a new edit starts from the current suggestion, not the old one.
    await user.click(screen.getByRole('button', { name: 'Reset to suggestion' }))
    await user.click(screen.getByRole('button', { name: 'Discard edits' }))
    await user.type(box, ' Thanks!')
    expect(screen.queryByText(/The order changed after this draft was started/)).not.toBeInTheDocument()
    expect(readDraft('T501')?.base).toBe(reply.reply)
  })

  it('reports a copy only after the clipboard write resolves', async () => {
    let resolve!: () => void
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets?ticket=T501' })
    const writeText = vi
      .spyOn(navigator.clipboard, 'writeText')
      .mockReturnValue(new Promise<void>((r) => (resolve = r)))
    await user.type(await editor(), ' Thanks!')
    await user.click(screen.getByRole('button', { name: 'Copy reply' }))
    expect(writeText).toHaveBeenCalledWith(`${reply.reply} Thanks!`)
    expect(screen.queryByText('Reply copied to clipboard.')).not.toBeInTheDocument()
    resolve()
    expect(await screen.findByText('Reply copied to clipboard.')).toBeInTheDocument()
  })

  it('selects the text for manual copying when the clipboard is unavailable', async () => {
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets?ticket=T501' })
    vi.spyOn(navigator.clipboard, 'writeText').mockRejectedValue(new Error('denied'))
    const box = (await editor()) as HTMLTextAreaElement
    await user.click(screen.getByRole('button', { name: 'Copy reply' }))
    expect(await screen.findByText(/Couldn't access the clipboard/)).toBeInTheDocument()
    expect(box).toHaveFocus()
    expect(box.selectionEnd - box.selectionStart).toBe(reply.reply.length)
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

  it('Back returns to the queue and focuses the ticket that was open', async () => {
    const { user } = renderWithProviders(<TicketsPage />, { route: '/tickets' })
    await user.click((await screen.findAllByTestId('ticket-item'))[1])
    await editor()
    await user.click(screen.getByRole('button', { name: 'Back to tickets' }))
    expect(screen.getAllByTestId('ticket-item')[1]).toHaveFocus()
  })
})
