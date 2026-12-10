import { Bot, Clock, Database, KeyRound } from 'lucide-react'
import type { ReactNode } from 'react'

import { Card, CardHeader, ErrorState, LoadingState, PageHeader } from '../components/ui'
import { useAppSettings } from '../hooks/queries'
import { formatDateTime } from '../utils/format'

function Row({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex flex-wrap justify-between gap-2 px-5 py-3 text-sm">
      <dt className="text-ink-500">{label}</dt>
      <dd className="font-medium text-ink-900">{value}</dd>
    </div>
  )
}

export function SettingsPage() {
  const { data, isPending, isError, error, refetch } = useAppSettings()
  return (
    <>
      <PageHeader
        title="Settings"
        description="Read-only view of the running configuration. Change values in backend/.env and restart the API."
      />
      {isPending && <LoadingState />}
      {isError && <ErrorState message={error.message} onRetry={() => refetch()} />}
      {data && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Card as="section">
            <CardHeader title="Order flags" icon={<Clock className="size-4" />} />
            <dl className="divide-y divide-ink-100">
              <Row label="Current time used for flags" value={formatDateTime(data.as_of)} />
              <Row
                label="Clock"
                value={data.clock_pinned ? 'Pinned to dataset snapshot (AS_OF_DATE)' : 'System clock'}
              />
              <Row label="Delayed after" value={`${data.delayed_threshold_days} days in 'shipped'`} />
              <Row label="Environment" value={data.app_env} />
            </dl>
          </Card>
          <Card as="section">
            <CardHeader title="Brew Buddy" icon={<Bot className="size-4" />} />
            <dl className="divide-y divide-ink-100">
              <Row label="Provider" value={data.llm_provider} />
              <Row label="Model" value={<code className="font-mono">{data.llm_model}</code>} />
              <Row
                label="API key"
                value={
                  <span className="inline-flex items-center gap-1">
                    <KeyRound className="size-3.5" aria-hidden />
                    {data.api_key_configured ? 'Configured' : 'Missing'}
                  </span>
                }
              />
              <Row label="Knowledge base entries" value={data.kb_entries} />
              <Row label="Retrieved entries per question" value={`up to ${data.retrieval_top_k}`} />
              <Row label="Confidence threshold (BM25)" value={data.retrieval_min_score} />
              <Row label="Answer cache" value={data.cache_enabled ? 'On' : 'Off'} />
              <Row label="Evaluation API" value={data.eval_api_enabled ? 'Enabled (dev)' : 'Disabled'} />
            </dl>
          </Card>
          <Card as="section" className="lg:col-span-2">
            <CardHeader title="Data" icon={<Database className="size-4" />} />
            <p className="px-5 py-4 text-sm text-ink-600">
              Orders and tickets live in SQLite (<code className="font-mono">backend/daily_brew.db</code>).
              Regenerate the sample data with{' '}
              <code className="font-mono">python -m scripts.generate_data</code> and reload it with{' '}
              <code className="font-mono">python -m scripts.init_db --reset</code>.
            </p>
          </Card>
        </div>
      )}
    </>
  )
}
