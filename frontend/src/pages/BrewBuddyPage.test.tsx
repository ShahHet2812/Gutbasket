import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError, api } from '../services/api'
import { chatAnswer, health } from '../test/fixtures'
import { renderWithProviders } from '../test/render'
import { BrewBuddyPage } from './BrewBuddyPage'

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>()
  return { ...actual, api: { ...actual.api, chat: vi.fn(), brewBuddyHealth: vi.fn() } }
})
const mocked = vi.mocked(api)

beforeEach(() => {
  mocked.brewBuddyHealth.mockResolvedValue(health)
})

const composer = () => screen.getByLabelText('Message Brew Buddy')

describe('BrewBuddyPage', () => {
  it('sends a message and renders the answer with a route label and staff-only details', async () => {
    mocked.chat.mockResolvedValue(chatAnswer)
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(composer(), 'How do I make cold brew at home?')
    await user.click(screen.getByRole('button', { name: 'Send message' }))

    expect(mocked.chat).toHaveBeenCalledWith('How do I make cold brew at home?')
    expect(await screen.findByText(chatAnswer.answer)).toBeInTheDocument()
    expect(screen.getByText('Answered from knowledge base')).toBeInTheDocument()
    const details = screen.getByText('How this answer was produced').closest('details')!
    expect(details).not.toHaveAttribute('open')
    expect(within(details).getByRole('list', { name: 'Knowledge base sources' })).toHaveTextContent('kb-002')
    expect(within(details).getByText(/420 in \/ 40 out tokens \(estimated\)/)).toHaveTextContent(
      /· 10 ms · no charge \(offline mock\)$/,
    )
    expect(composer()).toHaveValue('')
  })

  it('shows measured provider cost and readable latency', async () => {
    mocked.chat.mockResolvedValue({
      ...chatAnswer,
      usage_source: 'provider',
      latency_s: 1.234,
      cost_inr: 0.0123,
    })
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(composer(), 'How do I make cold brew at home?{Enter}')
    expect(await screen.findByText('420 in / 40 out tokens · 1.2 s · ₹0.0123')).toBeInTheDocument()
  })

  it('Enter sends and Shift+Enter inserts a new line', async () => {
    mocked.chat.mockResolvedValue(chatAnswer)
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(composer(), 'line one{Shift>}{Enter}{/Shift}line two')
    expect(composer()).toHaveValue('line one\nline two')
    expect(mocked.chat).not.toHaveBeenCalled()
    await user.keyboard('{Enter}')
    expect(mocked.chat).toHaveBeenCalledWith('line one\nline two')
  })

  it('shows a loading indicator while waiting', async () => {
    mocked.chat.mockReturnValue(new Promise(() => {}))
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(composer(), 'hi there{Enter}')
    expect(await screen.findByText(/Brew Buddy is\s+thinking…/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Send message' })).toBeDisabled()
  })

  it('shows an error and retries the last question', async () => {
    mocked.chat
      .mockRejectedValueOnce(new ApiError(500, 'internal_error', 'Something went wrong'))
      .mockResolvedValueOnce(chatAnswer)
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(composer(), 'cold brew recipe{Enter}')
    expect(await screen.findByRole('alert')).toHaveTextContent('Something went wrong')
    await user.click(screen.getByRole('button', { name: /retry/i }))
    expect(await screen.findByText(chatAnswer.answer)).toBeInTheDocument()
    expect(mocked.chat).toHaveBeenLastCalledWith('cold brew recipe')
  })

  it('labels hand-over replies that skipped the AI', async () => {
    mocked.chat.mockResolvedValue({
      ...chatAnswer,
      route: 'order_handover',
      sources: [],
      llm_called: false,
      input_tokens: 0,
      output_tokens: 0,
      usage_source: 'none',
      answer: 'Please share your order number.',
    })
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.click(screen.getByRole('button', { name: 'Where is my order?' }))
    expect(await screen.findByText('Support instructions · no AI call')).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'Knowledge base sources' })).not.toBeInTheDocument()
    expect(screen.getByText('No model call was made.')).toBeInTheDocument()
  })

  it('labels medical referrals and budget fallbacks', async () => {
    mocked.chat
      .mockResolvedValueOnce({ ...chatAnswer, route: 'medical_referral', medical: true, llm_called: false })
      .mockResolvedValueOnce({ ...chatAnswer, route: 'budget_exhausted', llm_called: false })
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(composer(), 'pregnant cold brew?{Enter}')
    expect(await screen.findByText('Health question · referred to a doctor')).toBeInTheDocument()
    await user.type(composer(), 'another{Enter}')
    expect(await screen.findByText('AI budget unavailable · fallback reply')).toBeInTheDocument()
  })

  it('shows the offline label when running on the mock provider', async () => {
    renderWithProviders(<BrewBuddyPage />)
    expect(await screen.findByText(/Offline · mock provider/)).toBeInTheDocument()
    expect(screen.getByText(/No API calls or charges are made/)).toBeInTheDocument()
  })

  it('shows spend against the daily budget for a live provider', async () => {
    mocked.brewBuddyHealth.mockResolvedValue({
      ...health,
      provider: 'gemini',
      mock_mode: false,
      provider_status: 'ok',
      spent_today_inr: 1.25,
    })
    renderWithProviders(<BrewBuddyPage />)
    expect(await screen.findByText(/Spent or reserved today ₹1.25 of ₹50.00/)).toBeInTheDocument()
    expect(screen.queryByText(/Offline/)).not.toBeInTheDocument()
  })

  it('does not send blank messages', async () => {
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(composer(), '   {Enter}')
    expect(mocked.chat).not.toHaveBeenCalled()
  })
})
