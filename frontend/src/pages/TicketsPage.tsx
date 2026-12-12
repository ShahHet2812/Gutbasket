import { ArrowLeft, AtSign, Inbox, Mail, MessageCircle, Phone, PhoneCall, X } from 'lucide-react'
import { useLayoutEffect, useRef, type ReactNode } from 'react'
import { Link, useSearchParams } from 'react-router-dom'

import { MultiTicketBadge, Pill } from '../components/badges'
import { OrderCard } from '../components/OrderCard'
import { ReplyEditor } from '../components/ReplyEditor'
import {
  Button,
  Card,
  CardHeader,
  EmptyState,
  ErrorState,
  LoadingState,
  LoadMore,
  PageHeader,
} from '../components/ui'
import { useSuggestedReply, useTicket, useTickets } from '../hooks/queries'
import type { Ticket, TicketStatusFilter } from '../types/api'
import { cx } from '../utils/cx'
import { readDraft } from '../utils/drafts'
import { formatDateTime, formatPhone, titleCase } from '../utils/format'

const STATUSES: TicketStatusFilter[] = ['open', 'closed', 'all']
const isStatus = (v: string | null): v is TicketStatusFilter => STATUSES.includes(v as TicketStatusFilter)

const CHANNEL_ICON: Record<string, ReactNode> = {
  whatsapp: <MessageCircle className="size-3.5" aria-hidden />,
  email: <Mail className="size-3.5" aria-hidden />,
  phone: <PhoneCall className="size-3.5" aria-hidden />,
  instagram: <AtSign className="size-3.5" aria-hidden />,
}

function ChannelPill({ channel }: { channel: string }) {
  return (
    <Pill>
      {CHANNEL_ICON[channel]}
      {titleCase(channel)}
    </Pill>
  )
}

function TicketListItem({
  ticket,
  selected,
  onSelect,
}: {
  ticket: Ticket
  selected: boolean
  onSelect: () => void
}) {
  const hasDraft = readDraft(ticket.ticket_id) !== null
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-current={selected ? 'true' : undefined}
      data-testid="ticket-item"
      data-ticket-id={ticket.ticket_id}
      className={cx(
        'w-full border-l-4 px-4 py-3 text-left transition-colors',
        selected ? 'border-l-primary bg-primary-soft' : 'border-l-transparent hover:bg-sunken',
      )}
    >
      <span className="flex items-center justify-between gap-2">
        <span className="truncate text-sm font-semibold">{ticket.customer_name ?? 'Unknown customer'}</span>
        <span className="shrink-0 font-mono text-xs text-muted">{ticket.ticket_id}</span>
      </span>
      <span className="mt-0.5 block truncate text-sm text-muted">{ticket.message}</span>
      <span className="mt-2 flex flex-wrap items-center gap-1.5">
        <ChannelPill channel={ticket.channel} />
        {ticket.status !== 'open' && <Pill>{titleCase(ticket.status)}</Pill>}
        {ticket.has_multiple_open_tickets && <MultiTicketBadge count={ticket.open_ticket_count} />}
        {hasDraft && <Pill className="bg-accent-soft text-accent ring-accent/30">Draft</Pill>}
        <span className="ml-auto text-xs text-muted tabular-nums">{formatDateTime(ticket.created_at)}</span>
      </span>
    </button>
  )
}

function TicketDetail({ ticketId, onBack }: { ticketId: string; onBack: () => void }) {
  const ticket = useTicket(ticketId)
  const reply = useSuggestedReply(ticketId)

  const back = (
    <Button variant="ghost" onClick={onBack} className="-ml-2 lg:hidden">
      <ArrowLeft className="size-4" aria-hidden /> Back to tickets
    </Button>
  )
  if (ticket.isPending)
    return (
      <>
        {back}
        <LoadingState label="Loading ticket…" />
      </>
    )
  if (ticket.isError)
    return (
      <>
        {back}
        <ErrorState message={ticket.error.message} onRetry={() => ticket.refetch()} />
      </>
    )
  const t = ticket.data

  return (
    <div className="space-y-4">
      {back}
      <Card className="p-4 sm:p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="min-w-0">
            <p className="font-mono text-xs text-muted">{t.ticket_id}</p>
            <h2 className="text-xl text-espresso">{t.customer_name ?? 'Unknown customer'}</h2>
            <p className="flex items-center gap-1 text-sm text-muted tabular-nums">
              <Phone className="size-3.5" aria-hidden /> {formatPhone(t.customer_phone)}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <ChannelPill channel={t.channel} />
            <Pill>{titleCase(t.status)}</Pill>
            {t.has_multiple_open_tickets && <MultiTicketBadge count={t.open_ticket_count} />}
          </div>
        </div>
        <blockquote className="mt-4 rounded-lg border-l-4 border-accent bg-canvas px-4 py-3 text-sm">
          “{t.message}”
          <footer className="mt-1 text-xs text-muted">
            Received <time dateTime={t.created_at}>{formatDateTime(t.created_at)}</time>
          </footer>
        </blockquote>
        {t.has_multiple_open_tickets && (
          <p className="mt-3 text-sm text-accent">
            This customer has {t.open_ticket_count} open tickets.{' '}
            <Link to={`/tickets?phone=${t.customer_phone}`} className="font-semibold underline">
              See them together
            </Link>
            , reply once and close the duplicates.
          </p>
        )}
      </Card>

      <section aria-labelledby="latest-order-heading">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h3 id="latest-order-heading" className="text-lg text-espresso">
            Latest order
          </h3>
          <Link
            to={`/orders?q=${t.customer_phone}&type=phone`}
            className="inline-flex min-h-11 items-center text-sm font-semibold text-primary underline"
          >
            Full order history
          </Link>
        </div>
        {t.latest_order ? (
          <OrderCard order={t.latest_order} latest />
        ) : (
          <Card>
            <EmptyState
              title="No orders on file for this number"
              description="Ask the customer for their order ID."
            />
          </Card>
        )}
      </section>

      <Card as="section" aria-labelledby="reply-heading">
        <CardHeader
          id="reply-heading"
          title="Reply"
          description="Drafted from the latest order. Review and edit, then copy it into the customer's channel."
        />
        <div className="p-4 sm:p-5">
          {reply.isPending && <LoadingState label="Preparing suggested reply…" />}
          {reply.isError && <ErrorState message={reply.error.message} onRetry={() => reply.refetch()} />}
          {reply.data && (
            <ReplyEditor
              key={reply.data.ticket_id}
              ticketId={reply.data.ticket_id}
              initialReply={reply.data.reply}
              warnings={reply.data.warnings}
            />
          )}
        </div>
      </Card>
    </div>
  )
}

export function TicketsPage() {
  const [params, setParams] = useSearchParams()
  const selected = params.get('ticket')
  const statusParam = params.get('status')
  const status: TicketStatusFilter = isStatus(statusParam) ? statusParam : 'open'
  const phone = params.get('phone') ?? undefined
  const tickets = useTickets(status, phone)
  const items = tickets.data?.pages.flatMap((p) => p.items) ?? []
  const total = tickets.data?.pages[0]?.total ?? 0

  // On narrow screens the queue is hidden while a ticket is open; Back returns to the same spot.
  const restore = useRef<{ y: number; id: string } | null>(null)

  const update = (changes: Record<string, string | null>) => {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(changes)) {
      if (v === null) next.delete(k)
      else next.set(k, v)
    }
    setParams(next)
  }

  const open = (id: string) => {
    restore.current = { y: window.scrollY, id }
    update({ ticket: id })
    if (!window.matchMedia?.('(min-width: 1024px)').matches) window.scrollTo?.(0, 0)
  }

  useLayoutEffect(() => {
    if (selected || !restore.current) return
    const { y, id } = restore.current
    restore.current = null
    window.scrollTo?.(0, y)
    document.querySelector<HTMLElement>(`[data-ticket-id="${id}"]`)?.focus({ preventScroll: true })
  }, [selected])

  return (
    <>
      <PageHeader
        title="Support Tickets"
        description="“Where is my order?” tickets with the customer's latest order and a reply to review and copy."
      />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[340px_minmax(0,1fr)]">
        <Card
          as="section"
          aria-label="Ticket queue"
          className={cx('self-start overflow-hidden', selected && 'hidden lg:block')}
        >
          <div
            className="flex flex-wrap items-center gap-1 border-b border-line p-2"
            role="group"
            aria-label="Filter by status"
          >
            {STATUSES.map((s) => (
              <button
                key={s}
                type="button"
                aria-pressed={status === s}
                onClick={() => update({ status: s === 'open' ? null : s })}
                className={cx(
                  'min-h-11 rounded-lg px-3 text-sm font-semibold',
                  status === s ? 'bg-espresso text-white' : 'text-ink hover:bg-sunken',
                )}
              >
                {titleCase(s)}
              </button>
            ))}
            {tickets.data && (
              <span className="ml-auto pr-2 text-xs text-muted tabular-nums">{total} tickets</span>
            )}
          </div>
          {phone && (
            <div className="flex items-center justify-between gap-2 border-b border-line bg-sunken px-4 py-1 text-sm">
              <span className="tabular-nums">Customer {formatPhone(phone)}</span>
              <Button variant="ghost" onClick={() => update({ phone: null })} aria-label="Show all customers">
                <X className="size-4" aria-hidden /> Clear
              </Button>
            </div>
          )}
          {tickets.isPending && <LoadingState label="Loading tickets…" />}
          {tickets.isError && (
            <div className="p-4">
              <ErrorState message={tickets.error.message} onRetry={() => tickets.refetch()} />
            </div>
          )}
          {tickets.isSuccess && items.length === 0 && <EmptyState title="No tickets" />}
          {items.length > 0 && (
            <>
              <ul className="divide-y divide-line lg:max-h-[calc(100vh-14rem)] lg:overflow-y-auto">
                {items.map((t) => (
                  <li key={t.ticket_id}>
                    <TicketListItem
                      ticket={t}
                      selected={t.ticket_id === selected}
                      onSelect={() => open(t.ticket_id)}
                    />
                  </li>
                ))}
              </ul>
              <LoadMore
                shown={items.length}
                total={total}
                hasMore={tickets.hasNextPage}
                loading={tickets.isFetchingNextPage}
                onMore={() => tickets.fetchNextPage()}
                noun="tickets"
              />
            </>
          )}
        </Card>

        <div className={cx('min-w-0', !selected && 'hidden lg:block')}>
          {selected ? (
            <TicketDetail ticketId={selected} onBack={() => update({ ticket: null })} />
          ) : (
            <Card>
              <EmptyState
                icon={<Inbox className="size-5" aria-hidden />}
                title="Select a ticket"
                description="Pick a ticket to see the customer's latest order and a suggested reply."
              />
            </Card>
          )}
        </div>
      </div>
    </>
  )
}
