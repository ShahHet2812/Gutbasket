import { BarChart3, FlaskConical, IndianRupee, Truck } from 'lucide-react'

import { Card, CardHeader, EmptyState, ErrorState, LoadingState, PageHeader } from '../components/ui'
import { useAnalytics, useEvaluationResults } from '../hooks/queries'
import type { EvalComparison, LabelCount } from '../types/api'
import { formatINR, formatNumber, titleCase } from '../utils/format'

function BarList({ data, label }: { data: LabelCount[]; label: string }) {
  const max = Math.max(1, ...data.map((d) => d.count))
  const total = data.reduce((sum, d) => sum + d.count, 0)
  return (
    <ul className="space-y-3 p-5" aria-label={label}>
      {data.map((d) => (
        <li key={d.label}>
          <div className="mb-1 flex justify-between text-sm">
            <span className="text-ink-700">{titleCase(d.label)}</span>
            <span className="font-medium text-ink-900">
              {formatNumber(d.count)}{' '}
              <span className="font-normal text-ink-400">({Math.round((d.count / total) * 100)}%)</span>
            </span>
          </div>
          <div className="h-2 rounded-full bg-ink-100">
            <div className="h-2 rounded-full bg-brew-500" style={{ width: `${(d.count / max) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

function DailyChart({ data }: { data: LabelCount[] }) {
  const max = Math.max(1, ...data.map((d) => d.count))
  return (
    <div className="p-5">
      <div
        className="flex h-40 items-end gap-1"
        role="img"
        aria-label={`Daily orders for the last ${data.length} days`}
      >
        {data.map((d) => (
          <div
            key={d.label}
            title={`${d.label}: ${d.count} orders`}
            className="flex-1 rounded-t bg-brew-400 hover:bg-brew-600"
            style={{ height: `${(d.count / max) * 100}%` }}
          />
        ))}
      </div>
      {data.length > 0 && (
        <div className="mt-2 flex justify-between text-xs text-ink-400">
          <span>{data[0].label}</span>
          <span>{data[data.length - 1].label}</span>
        </div>
      )}
    </div>
  )
}

const val = (v: number | null, suffix = '') => (v === null ? 'pending' : `${v}${suffix}`)

function EvaluationTable({ c }: { c: EvalComparison }) {
  const rows: [string, (s: EvalComparison['baseline']) => string][] = [
    ['Avg input tokens', (s) => val(s.avg_input_tokens, c.is_live_benchmark ? '' : ' (est.)')],
    ['Avg output tokens', (s) => (c.is_live_benchmark ? val(s.avg_output_tokens) : 'n/a (mock)')],
    [
      'Est. cost / 1,000 questions',
      (s) =>
        !c.is_live_benchmark
          ? 'n/a (mock)'
          : s.cost_per_1000_inr === null
            ? 'pending'
            : `₹${s.cost_per_1000_inr}`,
    ],
    ['Avg latency', (s) => (c.is_live_benchmark ? val(s.avg_latency_s, 's') : 'n/a (mock)')],
    ['Good answers (of 15)', (s) => val(s.good_answers)],
    ['LLM calls', (s) => `${s.llm_calls}/${s.questions}`],
  ]
  return (
    <div className="p-5">
      {!c.is_live_benchmark && (
        <p className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-sm text-amber-900">
          Offline mock run: token figures are character-based estimates of the prompts. Run the live benchmark
          with an API key for real numbers.
        </p>
      )}
      <div className="overflow-x-auto">
        <table className="w-full min-w-[420px] text-sm">
          <caption className="sr-only">Baseline versus optimised Brew Buddy</caption>
          <thead>
            <tr className="border-b border-ink-200 text-left text-ink-500">
              <th scope="col" className="py-2 font-medium">
                Metric
              </th>
              <th scope="col" className="py-2 font-medium">
                Baseline
              </th>
              <th scope="col" className="py-2 font-medium">
                Optimised
              </th>
            </tr>
          </thead>
          <tbody>
            {rows.map(([label, fn]) => (
              <tr key={label} className="border-b border-ink-100">
                <th scope="row" className="py-2 text-left font-normal text-ink-700">
                  {label}
                </th>
                <td className="py-2 text-ink-900">{fn(c.baseline)}</td>
                <td className="py-2 font-medium text-ink-900">{fn(c.optimized)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-3 text-xs text-ink-400">
        {c.provider} · {c.model} · run {c.run_id}
      </p>
    </div>
  )
}

export function AnalyticsPage() {
  const analytics = useAnalytics(30)
  const evaluation = useEvaluationResults()

  return (
    <>
      <PageHeader
        title="Analytics"
        description="Order, courier and ticket breakdowns, plus the Brew Buddy cost benchmark."
      />
      {analytics.isPending && <LoadingState />}
      {analytics.isError && (
        <ErrorState message={analytics.error.message} onRetry={() => analytics.refetch()} />
      )}
      {analytics.data && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card as="section">
            <CardHeader title="Orders by status" icon={<BarChart3 className="size-4" />} />
            <BarList data={analytics.data.status_breakdown} label="Orders by status" />
          </Card>
          <Card as="section">
            <CardHeader title="Shipments by courier" icon={<Truck className="size-4" />} />
            <BarList data={analytics.data.courier_breakdown} label="Shipments by courier" />
          </Card>
          <Card as="section">
            <CardHeader title="Orders per day" description="Last 30 days" />
            <DailyChart data={analytics.data.daily_orders} />
          </Card>
          <Card as="section">
            <CardHeader title="Tickets by channel" />
            <BarList data={analytics.data.ticket_channels} label="Tickets by channel" />
            <div className="flex items-center gap-2 border-t border-ink-100 px-5 py-4 text-sm text-ink-600">
              <IndianRupee className="size-4 text-brew-600" aria-hidden />
              Revenue excluding returns:{' '}
              <span className="font-semibold text-ink-900">
                {formatINR(analytics.data.revenue_excluding_returns)}
              </span>
            </div>
          </Card>
        </div>
      )}

      <Card as="section" className="mt-6">
        <CardHeader
          title="Brew Buddy: baseline vs optimised"
          description="Results of eval/evaluation.py on the 15-question test set"
          icon={<FlaskConical className="size-4" />}
        />
        {evaluation.isPending && <LoadingState />}
        {evaluation.isError && (
          <EmptyState
            title="No evaluation results yet"
            description="Run `python ../eval/evaluation.py run` from the backend folder."
          />
        )}
        {evaluation.data && <EvaluationTable c={evaluation.data} />}
      </Card>
    </>
  )
}
