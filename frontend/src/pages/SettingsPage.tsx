import { useState, type ReactNode } from 'react'

import { Button, Card, CardHeader, ErrorState, LoadingState, PageHeader } from '../components/ui'
import { useAppSettings, useBudgetHolds, useReconcile } from '../hooks/queries'
import { formatDateTime } from '../utils/format'

import type { BudgetHold } from '../types/api'
import { inputStyles } from '../components/styles'

function Row({ label, value }: { label: string; value: ReactNode }) {
  return (
    <div className="flex flex-wrap justify-between gap-x-4 gap-y-1 px-4 py-3 text-sm sm:px-5">
      <dt className="text-muted">{label}</dt>
      <dd className="font-semibold tabular-nums">{value}</dd>
    </div>
  )
}

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <Card as="section" aria-labelledby={id}>
      <CardHeader id={id} title={title} />
      <dl className="divide-y divide-line">{children}</dl>
    </Card>
  )
}

const code = (v: ReactNode) => <code className="font-mono font-normal">{v}</code>

export function SettingsPage() {
  const { data, isPending, isError, error, refetch } = useAppSettings()
  return (
    <>
      <PageHeader title="Settings" description="Review the active configuration and support rules." />
      {isPending && <LoadingState />}
      {isError && <ErrorState message={error.message} onRetry={() => refetch()} />}
      {data && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <Section id="settings-time" title="Time and order rules">
            <Row label="Current time used for flags" value={formatDateTime(data.as_of)} />
            <Row
              label="Clock"
              value={data.clock_pinned ? 'Pinned to the dataset snapshot (AS_OF_DATE)' : 'System clock'}
            />
            <Row label="Business time zone" value={data.timezone} />
            <Row label="Delayed after" value={`${data.delayed_threshold_days} days since dispatch`} />
            <Row label="Environment" value={data.app_env} />
          </Section>
          <Section id="settings-ai" title="Brew Buddy">
            <Row label="Provider" value={data.llm_provider} />
            <Row label="Model" value={code(data.llm_model)} />
            <Row
              label="API key"
              value={
                data.llm_provider === 'mock'
                  ? 'Not used in demo'
                  : data.api_key_configured
                    ? 'Configured'
                    : 'Missing'
              }
            />
            <Row
              label="Daily AI budget"
              value={data.llm_daily_budget_inr ? `₹${data.llm_daily_budget_inr.toFixed(2)}` : 'Disabled'}
            />
            <Row label="Chat rate limit" value={`${data.chat_rate_limit_per_minute} per minute per user`} />
            <Row label="Knowledge base entries" value={data.kb_entries} />
            <Row label="Passages retrieved per question" value={`up to ${data.retrieval_top_k}`} />
            <Row label="Confidence threshold (BM25)" value={data.retrieval_min_score} />
            <Row label="Answer cache" value={data.cache_enabled ? 'On' : 'Off'} />
          </Section>
          <Section id="settings-access" title="Access">
            <Row
              label="Staff authentication"
              value={data.auth_mode === 'none' ? 'None (local demo only)' : titleOf(data.auth_mode)}
            />
            <Row
              label="Evaluation API"
              value={data.eval_api_enabled ? 'Enabled (mock runs only)' : 'Disabled'}
            />
          </Section>
          <Section id="settings-data" title="Data">
            <Row
              label="Database schema"
              value={
                data.schema_revision === data.schema_head
                  ? `Current (${data.schema_head})`
                  : `${data.schema_revision ?? 'unversioned'}, expected ${data.schema_head}`
              }
            />
            {data.app_env === 'demo' && (
              <Row label="Reload sample data" value={code('python -m scripts.db seed')} />
            )}
          </Section>
          {data.auth_mode === 'gateway' && data.llm_provider !== 'mock' && <BudgetReview />}
        </div>
      )}
    </>
  )
}

const titleOf = (mode: string) => (mode === 'gateway' ? 'Identity-aware gateway' : mode)

function BudgetReview() {
  const holds = useBudgetHolds()
  const [notice, setNotice] = useState('')
  return (
    <Card as="section" aria-labelledby="budget-review" className="lg:col-span-2">
      <CardHeader
        id="budget-review"
        title="Unsettled chat charges"
        description="Today’s reservations still open after 30 minutes, oldest first. Only record amounts confirmed by the provider."
        action={
          <Button variant="secondary" onClick={() => holds.refetch()}>
            Refresh
          </Button>
        }
      />
      <div className="p-4">
        {holds.isPending && <LoadingState />}
        {holds.error && <ErrorState message={holds.error.message} onRetry={() => holds.refetch()} />}
        <p role="status">{notice}</p>
        {holds.data?.length === 0 && <p className="text-muted">No reservations need review.</p>}
        {holds.data?.map((h) => (
          <HoldForm hold={h} key={h.id} onDone={setNotice} />
        ))}
      </div>
    </Card>
  )
}

function HoldForm({ hold, onDone }: { hold: BudgetHold; onDone: (message: string) => void }) {
  const save = useReconcile(() => onDone('Provider charge recorded.'))
  const [amount, setAmount] = useState('')
  const [verified, setVerified] = useState(false)
  return (
    <form
      className="grid gap-3 border-b border-line py-4 sm:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault()
        if (!amount || !verified || save.isPending) return
        save.mutate({ id: hold.id, actual: Number(amount) })
      }}
    >
      <div>
        <strong>₹{hold.reserved_inr.toFixed(6)} reserved</strong>
        <p>{formatDateTime(hold.reserved_at)}</p>
        <code className="break-all text-xs">{hold.id}</code>
      </div>
      <label>
        Confirmed charge (₹)
        <input
          className={inputStyles}
          type="number"
          min="0"
          max="1000000"
          step="0.000001"
          required
          value={amount}
          onChange={(e) => {
            setAmount(e.target.value)
            setVerified(false)
          }}
        />
      </label>
      <label className="flex min-h-11 items-center gap-2">
        <input type="checkbox" checked={verified} required onChange={(e) => setVerified(e.target.checked)} />I
        checked this charge against provider billing.
      </label>
      <Button type="submit" disabled={!amount || !verified || save.isPending}>
        Record charge
      </Button>
      {save.error && <p role="alert">{save.error.message}</p>}
    </form>
  )
}
