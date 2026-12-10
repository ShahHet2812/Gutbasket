import { screen } from '@testing-library/react'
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

describe('BrewBuddyPage', () => {
  it('sends a message and renders the grounded answer with sources', async () => {
    mocked.chat.mockResolvedValue(chatAnswer)
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(screen.getByLabelText('Message Brew Buddy'), 'How do I make cold brew at home?')
    await user.click(screen.getByRole('button', { name: 'Send message' }))

    expect(mocked.chat).toHaveBeenCalledWith('How do I make cold brew at home?')
    expect(await screen.findByText(chatAnswer.answer)).toBeInTheDocument()
    expect(screen.getByRole('list', { name: 'Knowledge base sources' })).toHaveTextContent('kb-002')
    expect(screen.getByText('Answered from knowledge base')).toBeInTheDocument()
    expect(screen.getByText(/\(estimated\)/)).toBeInTheDocument()
    expect(screen.getByLabelText('Message Brew Buddy')).toHaveValue('')
  })

  it('shows a loading indicator while waiting', async () => {
    mocked.chat.mockReturnValue(new Promise(() => {}))
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(screen.getByLabelText('Message Brew Buddy'), 'hi there{Enter}')
    expect(await screen.findByText('Brew Buddy is thinking…')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Send message' })).toBeDisabled()
  })

  it('shows an error and retries the last question', async () => {
    mocked.chat
      .mockRejectedValueOnce(new ApiError(500, 'internal_error', 'Something went wrong'))
      .mockResolvedValueOnce(chatAnswer)
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(screen.getByLabelText('Message Brew Buddy'), 'cold brew recipe{Enter}')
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
      answer: 'Please share your order number.',
    })
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.click(screen.getByRole('button', { name: 'Where is my order?' }))
    expect(await screen.findByText('Handed to support · no AI call')).toBeInTheDocument()
    expect(screen.queryByRole('list', { name: 'Knowledge base sources' })).not.toBeInTheDocument()
  })

  it('warns when running on the mock provider', async () => {
    renderWithProviders(<BrewBuddyPage />)
    expect(await screen.findByText(/Offline mock provider/)).toBeInTheDocument()
  })

  it('does not send blank messages', async () => {
    const { user } = renderWithProviders(<BrewBuddyPage />)
    await user.type(screen.getByLabelText('Message Brew Buddy'), '   {Enter}')
    expect(mocked.chat).not.toHaveBeenCalled()
  })
})
