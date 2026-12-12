import { screen, within } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError, api } from '../services/api'
import { mockComparison, stats } from '../test/fixtures'
import { renderWithProviders } from '../test/render'
import type { EvalComparison } from '../types/api'
import { AnalyticsPage } from './AnalyticsPage'

vi.mock('../services/api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../services/api')>()
  return { ...actual, api: { ...actual.api, analytics: vi.fn(), evaluationResults: vi.fn() } }
})
const mocked = vi.mocked(api)

beforeEach(() => {
  mocked.analytics.mockResolvedValue({
    as_of: stats.as_of,
    status_breakdown: [
      { label: 'delivered', count: 3 },
      { label: 'shipped', count: 1 },
    ],
    courier_breakdown: [],
    ticket_channels: [],
    daily_orders: [],
    revenue_excluding_returns: 1234,
  })
})

const row = (name: string) => screen.getByRole('row', { name: new RegExp(`^${name}`) })

describe('AnalyticsPage', () => {
  it('renders order breakdowns', async () => {
    mocked.evaluationResults.mockResolvedValue(mockComparison)
    renderWithProviders(<AnalyticsPage />)
    expect(await screen.findByRole('list', { name: 'Orders by status' })).toHaveTextContent(
      'Delivered3 (75%)',
    )
    expect(screen.getByText('₹1,234')).toBeInTheDocument()
  })

  it('pairs baseline and optimised results and explains each unavailable figure for a mock run', async () => {
    mocked.evaluationResults.mockResolvedValue(mockComparison)
    renderWithProviders(<AnalyticsPage />)
    expect(await screen.findByText('Offline mock rehearsal')).toBeInTheDocument()
    expect(row('Mean input tokens / question \\(estimated\\)')).toHaveTextContent('2388.3350.7')
    const cost = row('Cost per 1,000 questions')
    expect(within(cost).getAllByText('Unavailable')).toHaveLength(2)
    expect(cost).toHaveTextContent('Not measured in an offline mock run')
    expect(row('Good answers')).toHaveTextContent('Not graded yet')
    expect(row('Answered without an AI call')).toHaveTextContent('06')
    expect(screen.getByText(/no cost, latency or quality claim is made/)).toBeInTheDocument()
    expect(screen.queryByText(/down .*%/)).not.toBeInTheDocument()
  })

  it('shows measured cost and savings only for a complete, graded live run', async () => {
    const live: EvalComparison = {
      ...mockComparison,
      kind: 'live',
      is_live_benchmark: true,
      baseline: { ...mockComparison.baseline, inr_per_1000: 10, good_answers: 12 },
      optimized: { ...mockComparison.optimized, inr_per_1000: 4, good_answers: 13 },
      quality: {
        status: 'complete',
        problems: [],
        regressions: [],
        critical_regressions: [],
        improvements: [3],
      },
      verdict: {
        claim_allowed: true,
        cheaper: true,
        not_worse: true,
        summary: 'Optimised version is cheaper.',
      },
      savings_pct: 60,
    }
    mocked.evaluationResults.mockResolvedValue(live)
    renderWithProviders(<AnalyticsPage />)
    expect(await screen.findByText('Live benchmark')).toBeInTheDocument()
    expect(row('Cost per 1,000 questions')).toHaveTextContent('₹10.00₹4.00')
    expect(row('Good answers')).toHaveTextContent('12 of 1513 of 15')
    expect(screen.getByText('Cost per 1,000 questions down 60.0%.')).toBeInTheDocument()
  })

  it('refuses to read a results file in the old format', async () => {
    const old: Partial<EvalComparison> = { ...mockComparison }
    delete old.schema_version
    mocked.evaluationResults.mockResolvedValue(old as EvalComparison)
    renderWithProviders(<AnalyticsPage />)
    expect(await screen.findByText(/predates the current format/)).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('explains why results are unavailable', async () => {
    mocked.evaluationResults.mockRejectedValueOnce(new ApiError(404, 'not_found', 'none'))
    const { unmount } = renderWithProviders(<AnalyticsPage />)
    expect(await screen.findByText(/No evaluation run has been published yet/)).toBeInTheDocument()
    unmount()

    mocked.evaluationResults.mockRejectedValueOnce(new ApiError(403, 'forbidden', 'no'))
    renderWithProviders(<AnalyticsPage />)
    expect(await screen.findByText(/need the admin role/)).toBeInTheDocument()
  })
})
