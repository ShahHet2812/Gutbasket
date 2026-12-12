import { Phone, Search, SearchX, User } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { MultiTicketBadge, StatusBadge } from '../components/badges'
import { OrderCard } from '../components/OrderCard'
import {
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorState,
  LoadingState,
  LoadMore,
  Notice,
  PageHeader,
} from '../components/ui'
import { inputStyles } from '../components/styles'
import { useFlaggedOrders, useOrderSearch } from '../hooks/queries'
import type { OrderFlag } from '../services/api'
import type { AwbCandidate, CustomerSummary, Order, SearchType } from '../types/api'
import { cx } from '../utils/cx'
import { formatDate, formatPhone, plural } from '../utils/format'

const TYPES: { value: SearchType; label: string }[] = [
  { value: 'auto', label: 'Auto-detect' },
  { value: 'phone', label: 'Phone number' },
  { value: 'order_id', label: 'Order ID' },
  { value: 'awb', label: 'AWB number' },
]

const VIEWS: { value: OrderFlag; label: string; description: string; empty: string }[] = [
  {
    value: 'delayed',
    label: 'Delayed',
    description: 'Dispatched more than the threshold ago and still not delivered. Longest first.',
    empty: 'No delayed shipments',
  },
  {
    value: 'dispatch-unknown',
    label: 'Dispatch date unavailable',
    description: 'Oldest orders first. Verify dispatch for orders older than the delay threshold.',
    empty: 'Every shipped order has a dispatch date',
  },
  {
    value: 'missing-tracking',
    label: 'Missing tracking',
    description: 'Shipped without a courier or AWB on record. Oldest order first.',
    empty: 'Every shipped order has tracking',
  },
]

const isSearchType = (v: string | null): v is SearchType => TYPES.some((t) => t.value === v)
const isView = (v: string | null): v is OrderFlag => VIEWS.some((t) => t.value === v)

function CustomerPanel({ customer }: { customer: CustomerSummary }) {
  return (
    <Card className="p-4 sm:p-5" aria-label="Customer">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-full bg-sunken text-espresso">
            <User className="size-5" aria-hidden />
          </span>
          <div>
            <h2 className="text-lg text-espresso">{customer.name}</h2>
            <p className="flex items-center gap-1 text-sm text-muted tabular-nums">
              <Phone className="size-3.5" aria-hidden />
              {formatPhone(customer.phone)}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="rounded-md bg-sunken px-2.5 py-1">{plural(customer.total_orders, 'order')}</span>
          {customer.has_multiple_open_tickets ? (
            <MultiTicketBadge count={customer.open_tickets} />
          ) : (
            <span className="rounded-md bg-sunken px-2.5 py-1">
              {customer.open_tickets} open {customer.open_tickets === 1 ? 'ticket' : 'tickets'}
            </span>
          )}
          {customer.open_tickets > 0 && (
            <Link
              to={`/tickets?phone=${customer.phone}`}
              className="inline-flex min-h-11 items-center font-semibold text-primary underline"
            >
              View tickets
            </Link>
          )}
        </div>
      </div>
    </Card>
  )
}

function AwbCandidates({ query, candidates }: { query: string; candidates: AwbCandidate[] }) {
  return (
    <Card as="section" aria-labelledby="awb-candidates">
      <CardHeader
        id="awb-candidates"
        title="Several customers share this AWB"
        description={`AWB ${query.toUpperCase()} is on orders for ${candidates.length} customers. Ask the customer for their order ID or the last 4 digits of their phone, then pick the order.`}
      />
      <ul className="divide-y divide-line">
        {candidates.map((c) => (
          <li key={c.order_id}>
            <Link
              to={`/orders?q=${c.order_id}&type=order_id`}
              className="flex min-h-11 flex-wrap items-center justify-between gap-2 px-4 py-3 hover:bg-sunken sm:px-5"
            >
              <span>
                <span className="font-mono text-sm font-semibold">{c.order_id}</span>
                <span className="block text-xs text-muted tabular-nums">
                  {c.customer_name} · phone ending {c.phone_last4} · ordered {formatDate(c.created_at)} ·{' '}
                  {c.courier ?? 'No courier'}
                </span>
              </span>
              <StatusBadge status={c.status} />
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  )
}

function OrderTimeline({
  orders,
  latestId,
  matchedId,
}: {
  orders: Order[]
  latestId: string | null
  matchedId: string | null
}) {
  return (
    <ol className="ml-2 space-y-4 border-l-2 border-line pl-5" data-testid="order-history">
      {orders.map((order) => (
        <li key={order.order_id} className="relative">
          <span
            aria-hidden
            className={cx(
              'absolute -left-[1.6875rem] top-5 size-3 rounded-full border-2 border-canvas',
              order.order_id === latestId ? 'bg-espresso' : 'bg-line-strong',
            )}
          />
          <OrderCard
            order={order}
            latest={order.order_id === latestId}
            matched={order.order_id === matchedId}
          />
        </li>
      ))}
    </ol>
  )
}

function SearchResults({ q, type }: { q: string; type: SearchType }) {
  const search = useOrderSearch(q, type)
  if (search.isPending) return <LoadingState label="Searching orders…" />
  if (!search.data) return <ErrorState message={search.error.message} onRetry={() => search.refetch()} />
  const data = search.data.pages[0]
  const orders = search.data.pages.flatMap((page) => page.orders)
  if (data.ambiguous) return <AwbCandidates query={data.query} candidates={data.candidates} />
  if (!data.found || !data.customer) {
    return (
      <Card>
        <EmptyState
          icon={<SearchX className="size-5" aria-hidden />}
          title={data.message ?? 'No orders found'}
          description="Check for typos. Phone numbers have 10 digits; order IDs look like DB10231; AWBs like DL883201."
        />
      </Card>
    )
  }
  return (
    <div className="space-y-5">
      <CustomerPanel customer={data.customer} />
      {data.matched_order && !orders.some((order) => order.order_id === data.matched_order_id) && (
        <OrderCard order={data.matched_order} matched />
      )}
      <section aria-labelledby="history-heading">
        <h2 id="history-heading" className="mb-3 text-lg text-espresso">
          Order history <span className="font-sans text-sm text-muted">· newest first</span>
        </h2>
        <OrderTimeline orders={orders} latestId={data.latest_order_id} matchedId={data.matched_order_id} />
        {search.isError ? (
          <ErrorState
            message={search.error.message}
            onRetry={() => (search.isFetchNextPageError ? search.fetchNextPage() : search.refetch())}
          />
        ) : search.hasNextPage ? (
          <LoadMore
            shown={orders.length}
            total={data.customer.total_orders}
            hasMore
            loading={search.isFetchingNextPage}
            onMore={() => search.fetchNextPage()}
            noun="orders"
          />
        ) : null}
      </section>
    </div>
  )
}

function FlaggedList({ view }: { view: (typeof VIEWS)[number] }) {
  const list = useFlaggedOrders(view.value, 10)
  const items = list.data?.pages.flatMap((p) => p.items) ?? []
  const total = list.data?.pages[0]?.total ?? 0
  return (
    <Card as="section" aria-labelledby="flag-heading">
      <CardHeader id="flag-heading" title={view.label} description={view.description} />
      {list.isPending && <LoadingState />}
      {list.isError && (
        <div className="p-4">
          <ErrorState message={list.error.message} onRetry={() => list.refetch()} />
        </div>
      )}
      {list.isSuccess && items.length === 0 && <EmptyState title={view.empty} />}
      {items.length > 0 && (
        <>
          <ul className="space-y-3 p-3 sm:p-4">
            {items.map((o) => (
              <li key={o.order_id}>
                <Link
                  to={`/orders?q=${o.order_id}&type=order_id`}
                  aria-label={`Open ${o.order_id} for ${o.customer_name}`}
                  className="block rounded-xl"
                >
                  <OrderCard order={o} className="hover:bg-sunken" />
                </Link>
              </li>
            ))}
          </ul>
          <LoadMore
            shown={items.length}
            total={total}
            hasMore={list.hasNextPage}
            loading={list.isFetchingNextPage}
            onMore={() => list.fetchNextPage()}
            noun="orders"
          />
        </>
      )}
    </Card>
  )
}

export function OrdersPage() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const typeParam = params.get('type')
  const type: SearchType = isSearchType(typeParam) ? typeParam : 'auto'
  const viewParam = params.get('view')
  const view = VIEWS.find((v) => v.value === (isView(viewParam) ? viewParam : 'delayed'))!

  const [input, setInput] = useState(q)
  const [inputType, setInputType] = useState<SearchType>(type)
  const [validation, setValidation] = useState<string | null>(null)

  useEffect(() => {
    setInput(q)
    setInputType(type)
  }, [q, type])

  const submit = (e: FormEvent) => {
    e.preventDefault()
    const value = input.trim()
    if (value.length < 3) {
      setValidation('Enter at least 3 characters: a phone number, order ID or AWB.')
      return
    }
    setValidation(null)
    setParams(inputType === 'auto' ? { q: value } : { q: value, type: inputType })
  }

  return (
    <>
      <PageHeader
        title="Order Tracking"
        description="Find a customer by phone number, order ID or AWB and see every order they have placed."
      />
      <Card className="mb-6 p-4 sm:p-5">
        <form
          onSubmit={submit}
          role="search"
          aria-label="Order search"
          className="flex flex-col gap-3 sm:flex-row sm:items-end"
        >
          <div className="sm:w-48">
            <label htmlFor="search-type" className="mb-1 block text-xs font-semibold text-muted">
              Search by
            </label>
            <select
              id="search-type"
              value={inputType}
              onChange={(e) => setInputType(e.target.value as SearchType)}
              className={inputStyles}
            >
              {TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>
          <div className="min-w-0 flex-1">
            <label htmlFor="order-search" className="mb-1 block text-xs font-semibold text-muted">
              Phone, order ID or AWB
            </label>
            <input
              id="order-search"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="e.g. 9876500011, DB10231 or DL883201"
              maxLength={40}
              aria-invalid={!!validation}
              aria-describedby={validation ? 'search-error' : undefined}
              className={inputStyles}
            />
          </div>
          <Button type="submit">
            <Search className="size-4" aria-hidden /> Search
          </Button>
        </form>
        {validation && (
          <p id="search-error" role="alert" className="mt-2 text-sm text-error">
            {validation}
          </p>
        )}
      </Card>

      {q ? (
        <SearchResults q={q} type={type} />
      ) : (
        <div className="space-y-4">
          <div role="group" aria-label="Exception list" className="flex flex-wrap gap-2">
            {VIEWS.map((v) => (
              <button
                key={v.value}
                type="button"
                aria-pressed={v.value === view.value}
                onClick={() => setParams({ view: v.value })}
                className={cx(
                  'min-h-11 rounded-lg border px-4 text-sm font-semibold transition-colors',
                  v.value === view.value
                    ? 'border-espresso bg-espresso text-white'
                    : 'border-line-strong bg-surface text-ink hover:bg-sunken',
                )}
              >
                {v.label}
              </button>
            ))}
          </div>
          <Notice>Search above for a customer, or work through an exception list.</Notice>
          <FlaggedList key={view.value} view={view} />
        </div>
      )}
    </>
  )
}
