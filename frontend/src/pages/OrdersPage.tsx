import { AlertTriangle, PackageSearch, Phone, Search, SearchX, User } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { MultiTicketBadge } from '../components/badges'
import { OrderCard } from '../components/OrderCard'
import {
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Pagination,
} from '../components/ui'
import { useDelayedOrders, useOrderSearch } from '../hooks/queries'
import type { CustomerSummary, SearchType } from '../types/api'
import { formatPhone } from '../utils/format'

const TYPES: { value: SearchType; label: string }[] = [
  { value: 'auto', label: 'Auto-detect' },
  { value: 'phone', label: 'Phone number' },
  { value: 'order_id', label: 'Order ID' },
  { value: 'awb', label: 'AWB number' },
]

const isSearchType = (v: string | null): v is SearchType => TYPES.some((t) => t.value === v)

function CustomerPanel({ customer }: { customer: CustomerSummary }) {
  return (
    <Card className="p-5" aria-label="Customer">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-3">
          <span className="grid size-10 place-items-center rounded-full bg-brew-100 text-brew-700">
            <User className="size-5" aria-hidden />
          </span>
          <div>
            <h2 className="text-base font-semibold text-ink-900">{customer.name}</h2>
            <p className="flex items-center gap-1 text-sm text-ink-500">
              <Phone className="size-3.5" aria-hidden />
              {formatPhone(customer.phone)}
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2 text-sm">
          <span className="rounded-lg bg-ink-50 px-2.5 py-1 text-ink-700">
            {customer.total_orders} {customer.total_orders === 1 ? 'order' : 'orders'}
          </span>
          {customer.has_multiple_open_tickets ? (
            <MultiTicketBadge count={customer.open_tickets} />
          ) : (
            <span className="rounded-lg bg-ink-50 px-2.5 py-1 text-ink-700">
              {customer.open_tickets} open {customer.open_tickets === 1 ? 'ticket' : 'tickets'}
            </span>
          )}
          {customer.open_tickets > 0 && (
            <Link to="/tickets" className="font-medium text-brew-700 hover:underline">
              View tickets
            </Link>
          )}
        </div>
      </div>
    </Card>
  )
}

function SearchResults({ q, type }: { q: string; type: SearchType }) {
  const { data, isPending, isError, error, refetch } = useOrderSearch(q, type)
  if (isPending) return <LoadingState label="Searching orders…" />
  if (isError) return <ErrorState message={error.message} onRetry={() => refetch()} />
  if (!data.found || !data.customer) {
    return (
      <Card>
        <EmptyState
          icon={<SearchX className="size-5" aria-hidden />}
          title={data.message ?? 'No orders found'}
          description="Check the number for typos. Phone numbers need 10 digits; order IDs look like DB10231; AWBs like DL883201."
        />
      </Card>
    )
  }
  return (
    <div className="space-y-4">
      <CustomerPanel customer={data.customer} />
      <section aria-labelledby="history-heading">
        <h2 id="history-heading" className="mb-3 text-sm font-semibold text-ink-700">
          Order history · newest first
        </h2>
        <ol className="space-y-3" data-testid="order-history">
          {data.orders.map((order) => (
            <li key={order.order_id}>
              <OrderCard order={order} highlighted={order.order_id === data.matched_order_id} />
            </li>
          ))}
        </ol>
      </section>
    </div>
  )
}

function DelayedPanel() {
  const [page, setPage] = useState(1)
  const { data, isPending, isError, error, refetch } = useDelayedOrders(page, 8)
  return (
    <Card as="section">
      <CardHeader
        title="Delayed shipments"
        description="Status 'shipped' and ordered more than 7 days ago. Search a customer to see their full history."
        icon={<AlertTriangle className="size-4" />}
      />
      {isPending && <LoadingState />}
      {isError && (
        <div className="p-4">
          <ErrorState message={error.message} onRetry={() => refetch()} />
        </div>
      )}
      {data && data.items.length === 0 && <EmptyState title="No delayed shipments" />}
      {data && data.items.length > 0 && (
        <>
          <ul className="space-y-3 p-4">
            {data.items.map((o) => (
              <li key={o.order_id}>
                <Link
                  to={`/orders?q=${o.order_id}`}
                  aria-label={`Open ${o.order_id} for ${o.customer_name}`}
                  className="block rounded-lg"
                >
                  <OrderCard order={o} />
                </Link>
              </li>
            ))}
          </ul>
          <Pagination
            page={data.page}
            pages={data.pages}
            total={data.total}
            onPage={setPage}
            label="Delayed shipments"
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
        description="Look up a customer by phone number, order ID or AWB to see all of their orders."
      />
      <Card className="mb-6 p-4 sm:p-5">
        <form
          onSubmit={submit}
          role="search"
          aria-label="Order search"
          className="flex flex-col gap-3 sm:flex-row sm:items-end"
        >
          <div className="sm:w-44">
            <label htmlFor="search-type" className="mb-1 block text-xs font-medium text-ink-600">
              Search by
            </label>
            <select
              id="search-type"
              value={inputType}
              onChange={(e) => setInputType(e.target.value as SearchType)}
              className="w-full rounded-lg border border-ink-200 bg-white px-3 py-2 text-sm"
            >
              {TYPES.map((t) => (
                <option key={t.value} value={t.value}>
                  {t.label}
                </option>
              ))}
            </select>
          </div>
          <div className="min-w-0 flex-1">
            <label htmlFor="order-search" className="mb-1 block text-xs font-medium text-ink-600">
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
              className="w-full rounded-lg border border-ink-200 bg-white px-3 py-2 text-sm placeholder:text-ink-400"
            />
          </div>
          <Button type="submit" className="sm:w-auto">
            <Search className="size-4" aria-hidden /> Search
          </Button>
        </form>
        {validation && (
          <p id="search-error" role="alert" className="mt-2 text-sm text-red-700">
            {validation}
          </p>
        )}
      </Card>

      {q ? (
        <SearchResults q={q} type={type} />
      ) : (
        <div className="space-y-6">
          <Card className="hidden sm:block">
            <EmptyState
              icon={<PackageSearch className="size-5" aria-hidden />}
              title="Search for a customer"
              description="Results show every order for that customer, newest first, with delayed and missing-tracking flags."
            />
          </Card>
          <DelayedPanel />
        </div>
      )}
    </>
  )
}
