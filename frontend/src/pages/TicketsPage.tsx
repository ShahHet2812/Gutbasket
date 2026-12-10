import { ArrowLeft, AtSign, Inbox, Mail, MessageCircle, Phone, PhoneCall } from 'lucide-react'
import { useState, type ReactNode } from 'react'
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
  PageHeader,
  Pagination,
} from '../components/ui'
import { cx } from '../utils/cx'
import { useSuggestedReply, useTicket, useTickets } from '../hooks/queries'
import type { Ticket } from '../types/api'
import { formatDateTime, formatPhone, titleCase } from '../utils/format'

type StatusFilter = 'open' | 'closed' | 'all'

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
  return (
    <button
      type="button"
      onClick={onSelect}
      aria-current={selected ? 'true' : undefined}
      data-testid="ticket-item"
      className={cx(
        'w-full px-4 py-3 text-left transition-colors',
        selected ? 'bg-brew-50' : 'hover:bg-ink-50',
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold text-ink-900">
          {ticket.customer_name ?? 'Unknown customer'}
        </span>
        <span className="font-mono text-xs text-ink-500">{ticket.ticket_id}</span>
      </div>
      <p className="mt-0.5 truncate text-sm text-ink-600">{ticket.message}</p>
      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        <ChannelPill channel={ticket.channel} />
        {ticket.status !== 'open' && <Pill>{titleCase(ticket.status)}</Pill>}
        {ticket.has_multiple_open_tickets && <MultiTicketBadge count={ticket.open_ticket_count} />}
        <span className="ml-auto text-xs text-ink-400">{formatDateTime(ticket.created_at)}</span>
      </div>
    </button>
  )
}

function TicketDetail({ ticketId, onBack }: { ticketId: string; onBack: () => void }) {
  const ticket = useTicket(ticketId)
  const reply = useSuggestedReply(ticketId)

  if (ticket.isPending) return <LoadingState label="Loading ticket…" />
  if (ticket.isError) return <ErrorState message={ticket.error.message} onRetry={() => ticket.refetch()} />
  const t = ticket.data

  return (
    <div className="space-y-4">
      <Button variant="ghost" onClick={onBack} className="-ml-2 lg:hidden">
        <ArrowLeft className="size-4" aria-hidden /> Back to tickets
      </Button>

      <Card className="p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="font-mono text-xs text-ink-500">{t.ticket_id}</p>
            <h2 className="text-lg font-semibold text-ink-900">{t.customer_name ?? 'Unknown customer'}</h2>
            <p className="flex items-center gap-1 text-sm text-ink-500">
              <Phone className="size-3.5" aria-hidden /> {formatPhone(t.customer_phone)}
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <ChannelPill channel={t.channel} />
            <Pill>{titleCase(t.status)}</Pill>
            {t.has_multiple_open_tickets && <MultiTicketBadge count={t.open_ticket_count} />}
          </div>
        </div>
        <blockquote className="mt-4 rounded-lg border-l-4 border-brew-300 bg-brew-50 px-4 py-3 text-sm text-ink-800">
          “{t.message}”
          <footer className="mt-1 text-xs text-ink-500">Received {formatDateTime(t.created_at)}</footer>
        </blockquote>
        {t.has_multiple_open_tickets && (
          <p className="mt-3 text-sm text-violet-800">
            This customer has {t.open_ticket_count} open tickets. Reply once and close the duplicates.
          </p>
        )}
      </Card>

      <section aria-labelledby="latest-order-heading">
        <div className="mb-2 flex items-center justify-between">
          <h3 id="latest-order-heading" className="text-sm font-semibold text-ink-700">
            Latest order
          </h3>
          <Link
            to={`/orders?q=${t.customer_phone}`}
            className="text-sm font-medium text-brew-700 hover:underline"
          >
            Full order history
          </Link>
        </div>
        {t.latest_order ? (
          <OrderCard order={t.latest_order} />
        ) : (
          <Card>
            <EmptyState
              title="No orders on file for this number"
              description="Ask the customer for their order ID."
            />
          </Card>
        )}
      </section>

      <Card as="section">
        <CardHeader
          title="Reply"
          description="Generated from the latest order status. Review and edit before using."
        />
        <div className="p-5">
          {reply.isPending && <LoadingState label="Preparing suggested reply…" />}
          {reply.isError && <ErrorState message={reply.error.message} onRetry={() => reply.refetch()} />}
          {reply.data && (
            <ReplyEditor
              key={reply.data.ticket_id}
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
  const [status, setStatus] = useState<StatusFilter>('open')
  const [page, setPage] = useState(1)
  const tickets = useTickets(status, page)

  const select = (id: string | null) => {
    const next = new URLSearchParams(params)
    if (id) next.set('ticket', id)
    else next.delete('ticket')
    setParams(next)
  }

  return (
    <>
      <PageHeader
        title="Support Tickets"
        description="Open “where is my order?” tickets with the customer's latest order and a suggested reply."
      />
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-[minmax(0,360px)_minmax(0,1fr)]">
        <Card
          as="section"
          aria-label="Ticket list"
          className={cx('self-start', selected && 'hidden lg:block')}
        >
          <div
            className="flex items-center gap-1 border-b border-ink-100 p-2"
            role="group"
            aria-label="Filter by status"
          >
            {(['open', 'closed', 'all'] as const).map((s) => (
              <button
                key={s}
                type="button"
                aria-pressed={status === s}
                onClick={() => {
                  setStatus(s)
                  setPage(1)
                }}
                className={cx(
                  'rounded-md px-3 py-1.5 text-sm font-medium',
                  status === s ? 'bg-ink-900 text-white' : 'text-ink-600 hover:bg-ink-100',
                )}
              >
                {titleCase(s)}
              </button>
            ))}
            {tickets.data && (
              <span className="ml-auto pr-2 text-xs text-ink-500">{tickets.data.total} tickets</span>
            )}
          </div>
          {tickets.isPending && <LoadingState label="Loading tickets…" />}
          {tickets.isError && (
            <div className="p-4">
              <ErrorState message={tickets.error.message} onRetry={() => tickets.refetch()} />
            </div>
          )}
          {tickets.data && tickets.data.items.length === 0 && <EmptyState title="No tickets" />}
          {tickets.data && tickets.data.items.length > 0 && (
            <>
              <ul className="divide-y divide-ink-100">
                {tickets.data.items.map((t) => (
                  <li key={t.ticket_id}>
                    <TicketListItem
                      ticket={t}
                      selected={t.ticket_id === selected}
                      onSelect={() => select(t.ticket_id)}
                    />
                  </li>
                ))}
              </ul>
              <Pagination
                page={tickets.data.page}
                pages={tickets.data.pages}
                total={tickets.data.total}
                onPage={setPage}
                label="Tickets"
              />
            </>
          )}
        </Card>

        <div className={cx(!selected && 'hidden lg:block')}>
          {selected ? (
            <TicketDetail ticketId={selected} onBack={() => select(null)} />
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
