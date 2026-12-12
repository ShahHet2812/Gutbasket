import type { ReactNode } from 'react'

import { Pill } from '../components/badges'
import { Card, CardHeader, EmptyState, ErrorState, LoadingState, Notice, PageHeader } from '../components/ui'
import { useAnalytics, useEvaluationResults } from '../hooks/queries'
import { ApiError } from '../services/api'
import type { EvalComparison, EvalSummary, LabelCount } from '../types/api'
import { formatDateTime, formatINR, formatNumber, titleCase } from '../utils/format'

function BarList({ data, label }: { data: LabelCount[]; label: string }) {
  if (data.length === 0) return <EmptyState title="No data in this period" />
  const max = Math.max(1, ...data.map((d) => d.count))
  const total = data.reduce((sum, d) => sum + d.count, 0)
  return (
    <ul className="space-y-3 p-4 sm:p-5" aria-label={label}>
      {data.map((d) => (
        <li key={d.label}>
          <div className="mb-1 flex justify-between gap-2 text-sm">
            <span>{titleCase(d.label)}</span>
            <span className="font-semibold tabular-nums">
              {formatNumber(d.count)}{' '}
              <span className="font-normal text-muted">({Math.round((d.count / total) * 100)}%)</span>
            </span>
          </div>
          <div className="h-2 rounded-full bg-sunken">
            <div className="h-2 rounded-full bg-primary" style={{ width: `${(d.count / max) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

function DailyChart({ data }: { data: LabelCount[] }) {
  if (data.length === 0) return <EmptyState title="No orders in this period" />
  const max = Math.max(1, ...data.map((d) => d.count))
  const total = data.reduce((sum, d) => sum + d.count, 0)
  return (
    <div className="p-4 sm:p-5">
      <div
        className="flex h-40 items-end gap-0.5"
        role="img"
        aria-label={`${formatNumber(total)} orders over ${data.length} days, peak ${max} in a day`}
      >
        {data.map((d) => (
          <div
            key={d.label}
            title={`${d.label}: ${d.count} orders`}
            className="flex-1 rounded-t bg-primary/70 hover:bg-primary-strong"
            style={{ height: `${(d.count / max) * 100}%` }}
          />
        ))}
      </div>
      <div className="mt-2 flex justify-between text-xs text-muted tabular-nums">
        <span>{data[0].label}</span>
        <span>{data[data.length - 1].label}</span>
      </div>
    </div>
  )
}

function Unavailable({ reason }: { reason: string }) {
  return (
    <span>
      <span className="font-semibold text-muted">Unavailable</span>
      <span className="block text-xs text-muted">{reason}</span>
    </span>
  )
}

type Cell = (s: EvalSummary) => ReactNode

function evaluationRows(c: EvalComparison): [string, Cell][] {
  const notMeasured = !c.is_live_benchmark
    ? 'Not measured in an offline mock run'
    : c.status !== 'complete'
      ? `Incomplete run: ${c.incomplete_reasons[0] ?? 'see notes'}`
      : 'Not reported'
  const ungraded =
    c.quality.status === 'pending'
      ? `Not graded yet${c.quality.problems[0] ? ` (${c.quality.problems[0]})` : ''}`
      : 'Not reported'
  const num = (v: number | null, digits: number, reason: string, suffix = '') =>
    v === null ? <Unavailable reason={reason} /> : `${v.toFixed(digits)}${suffix}`
  return [
    [
      c.is_live_benchmark ? 'Mean input tokens / question' : 'Mean input tokens / question (estimated)',
      (s) => num(s.mean_input_tokens, 1, 'Usage unknown for some calls'),
    ],
    ['Mean output tokens / question', (s) => num(s.mean_output_tokens, 1, notMeasured)],
    ['Mean latency / question', (s) => num(s.mean_latency_s, 2, notMeasured, ' s')],
    [
      'Cost per 1,000 questions',
      (s) =>
        s.inr_per_1000 === null ? <Unavailable reason={notMeasured} /> : `₹${s.inr_per_1000.toFixed(2)}`,
    ],
    [
      'Good answers',
      (s) =>
        s.good_answers === null ? <Unavailable reason={ungraded} /> : `${s.good_answers} of ${s.questions}`,
    ],
    ['Questions sent to the model', (s) => `${s.provider_successes} of ${s.questions}`],
    ['Answered without an AI call', (s) => `${s.intentional_skips}`],
    ['Provider attempts (retries)', (s) => `${s.provider_attempts} (${s.retries})`],
    ['Failures', (s) => `${s.failures}`],
  ]
}

function EvaluationResults({ c }: { c: EvalComparison }) {
  return (
    <div className="space-y-4 p-4 sm:p-5">
      <div className="flex flex-wrap items-center gap-2">
        <Pill
          className={
            c.is_live_benchmark
              ? 'bg-primary-soft text-primary-strong ring-primary/30'
              : 'bg-warn-soft text-warn ring-warn/30'
          }
        >
          {c.is_live_benchmark ? 'Live benchmark' : 'Offline mock rehearsal'}
        </Pill>
        <Pill className={c.status === 'complete' ? '' : 'bg-error-soft text-error ring-error/30'}>
          Run {c.status}
        </Pill>
        <Pill>Quality {c.quality.status === 'complete' ? 'graded' : 'not graded'}</Pill>
      </div>

      <Notice tone={c.verdict.claim_allowed ? 'info' : 'warn'}>
        <p className="font-semibold">{c.verdict.summary}</p>
        {c.savings_pct !== null && (
          <p className="mt-1 tabular-nums">Cost per 1,000 questions down {c.savings_pct.toFixed(1)}%.</p>
        )}
      </Notice>

      <div role="region" aria-label="Evaluation comparison" tabIndex={0} className="overflow-x-auto">
        <table className="w-full min-w-[30rem] text-sm tabular-nums">
          <caption className="sr-only">Baseline and optimised Brew Buddy on the same 15 questions</caption>
          <thead>
            <tr className="border-b border-line-strong text-left text-muted">
              <th scope="col" className="py-2 pr-3 font-semibold">
                Metric
              </th>
              <th scope="col" className="py-2 pr-3 font-semibold">
                Baseline
              </th>
              <th scope="col" className="py-2 font-semibold">
                Optimised
              </th>
            </tr>
          </thead>
          <tbody>
            {evaluationRows(c).map(([label, cell]) => (
              <tr key={label} className="border-b border-line align-top">
                <th scope="row" className="py-2 pr-3 text-left font-normal">
                  {label}
                </th>
                <td className="py-2 pr-3">{cell(c.baseline)}</td>
                <td className="py-2 font-semibold">{cell(c.optimized)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {(c.notes.length > 0 || c.incomplete_reasons.length > 0) && (
        <ul className="list-disc space-y-1 pl-5 text-sm text-muted">
          {[...c.incomplete_reasons, ...c.notes].map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
      )}

      <details className="rounded-lg border border-line">
        <summary className="flex min-h-11 cursor-pointer items-center px-3 text-sm font-semibold text-primary">
          Per-question results ({c.per_question.length})
        </summary>
        <div
          role="region"
          aria-label="Question results"
          tabIndex={0}
          className="overflow-x-auto border-t border-line"
        >
          <table className="w-full min-w-[40rem] text-sm tabular-nums">
            <caption className="sr-only">Per-question input tokens, route and grades</caption>
            <thead>
              <tr className="border-b border-line text-left text-muted">
                <th scope="col" className="px-3 py-2 font-semibold">
                  #
                </th>
                <th scope="col" className="px-3 py-2 font-semibold">
                  Question
                </th>
                <th scope="col" className="px-3 py-2 font-semibold">
                  Optimised route
                </th>
                <th scope="col" className="px-3 py-2 font-semibold">
                  Input tokens (base → opt)
                </th>
                <th scope="col" className="px-3 py-2 font-semibold">
                  Grades (base / opt)
                </th>
              </tr>
            </thead>
            <tbody>
              {c.per_question.map((q) => (
                <tr key={q.id} className="border-b border-line align-top">
                  <td className="px-3 py-2">{q.id}</td>
                  <td className="px-3 py-2">
                    {q.question}
                    {q.category && <span className="block text-xs text-muted">{q.category}</span>}
                  </td>
                  <td className="px-3 py-2">{titleCase(q.optimized_route)}</td>
                  <td className="px-3 py-2">
                    {q.baseline_input_tokens ?? '?'} → {q.optimized_input_tokens ?? '?'}
                  </td>
                  <td className="px-3 py-2">
                    {q.baseline_grade ?? 'ungraded'} / {q.optimized_grade ?? 'ungraded'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>

      <p className="text-xs text-muted">
        {c.provider} · {c.model} · run {c.run_id} · revision {c.revision ?? 'unknown'} · started{' '}
        {formatDateTime(c.started_at)} · usage {c.usage_basis}
      </p>
    </div>
  )
}

function EvaluationSection() {
  const evaluation = useEvaluationResults()
  let unavailable: string | null = null
  if (evaluation.isError) {
    const status = evaluation.error instanceof ApiError ? evaluation.error.status : 0
    unavailable =
      status === 404
        ? 'No evaluation run has been published yet. Run `python ../eval/evaluation.py run` from backend/.'
        : status === 403
          ? 'Evaluation results need the admin role.'
          : evaluation.error.message
  } else if (evaluation.data && typeof evaluation.data.schema_version !== 'number') {
    unavailable =
      'The published results file predates the current format. Rerun the evaluation to refresh it.'
  }
  return (
    <Card as="section" className="mt-6" aria-labelledby="eval-heading">
      <CardHeader
        id="eval-heading"
        title="Brew Buddy: baseline vs optimised"
        description="Paired results of eval/evaluation.py on the same 15 questions"
      />
      {evaluation.isPending && <LoadingState />}
      {unavailable && (
        <div className="p-4 sm:p-5">
          <Notice>
            <span className="font-semibold">Unavailable.</span> {unavailable}
          </Notice>
        </div>
      )}
      {evaluation.data && !unavailable && <EvaluationResults c={evaluation.data} />}
    </Card>
  )
}

export function AnalyticsPage() {
  const analytics = useAnalytics(30)

  return (
    <>
      <PageHeader
        title="Analytics"
        description="Order, courier and ticket breakdowns, and the Brew Buddy cost evaluation."
      />
      {analytics.isPending && <LoadingState />}
      {analytics.isError && (
        <ErrorState message={analytics.error.message} onRetry={() => analytics.refetch()} />
      )}
      {analytics.data && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card as="section" aria-labelledby="status-heading">
            <CardHeader id="status-heading" title="Orders by status" />
            <BarList data={analytics.data.status_breakdown} label="Orders by status" />
          </Card>
          <Card as="section" aria-labelledby="courier-heading">
            <CardHeader id="courier-heading" title="Shipments by courier" />
            <BarList data={analytics.data.courier_breakdown} label="Shipments by courier" />
          </Card>
          <Card as="section" aria-labelledby="daily-heading">
            <CardHeader id="daily-heading" title="Orders per day" description="Last 30 days" />
            <DailyChart data={analytics.data.daily_orders} />
          </Card>
          <Card as="section" aria-labelledby="channel-heading">
            <CardHeader id="channel-heading" title="Tickets by channel" />
            <BarList data={analytics.data.ticket_channels} label="Tickets by channel" />
            <p className="border-t border-line px-4 py-3 text-sm sm:px-5">
              Revenue excluding returns:{' '}
              <span className="font-semibold tabular-nums">
                {formatINR(analytics.data.revenue_excluding_returns)}
              </span>
            </p>
          </Card>
        </div>
      )}
      <EvaluationSection />
    </>
  )
}
