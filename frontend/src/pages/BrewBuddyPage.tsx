import { Bot, Loader2, SendHorizontal, ShieldCheck, User, WifiOff } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'

import { Pill } from '../components/badges'
import { Button, ErrorState, Notice } from '../components/ui'
import { useBrewBuddyHealth, useChat } from '../hooks/queries'
import type { BrewBuddyHealth, ChatResponse, ChatRoute } from '../types/api'
import { cx } from '../utils/cx'
import { formatNumber } from '../utils/format'

interface Message {
  id: number
  role: 'user' | 'assistant'
  text: string
  meta?: ChatResponse
}

const SUGGESTIONS = [
  'How do I make cold brew at home?',
  'cold brew kitne din chalega?',
  'Is it okay to drink cold brew during pregnancy?',
  'Where is my order?',
  'Who won the IPL?',
]

const ROUTE_LABEL: Record<ChatRoute, { label: string; className: string }> = {
  llm: {
    label: 'Answered from knowledge base',
    className: 'bg-primary-soft text-primary-strong ring-primary/30',
  },
  order_handover: { label: 'Support instructions · no AI call', className: '' },
  medical_referral: {
    label: 'Health question · referred to a doctor',
    className: 'bg-accent-soft text-accent ring-accent/30',
  },
  out_of_scope: { label: 'Out of scope · no AI call', className: '' },
  error_fallback: {
    label: 'Fallback reply · AI unavailable',
    className: 'bg-warn-soft text-warn ring-warn/30',
  },
  budget_exhausted: {
    label: 'AI budget unavailable · fallback reply',
    className: 'bg-warn-soft text-warn ring-warn/30',
  },
}

function usageLine(meta: ChatResponse) {
  if (!meta.llm_called) return 'No model call was made.'
  const tokens =
    meta.input_tokens === null || meta.output_tokens === null
      ? 'token usage unknown'
      : `${formatNumber(meta.input_tokens)} in / ${formatNumber(meta.output_tokens)} out tokens${
          meta.usage_source === 'estimated' ? ' (estimated)' : ''
        }`
  const latency =
    meta.latency_s < 1
      ? `${Math.max(1, Math.round(meta.latency_s * 1000))} ms`
      : `${meta.latency_s.toFixed(1)} s`
  const cost =
    meta.cost_inr !== null
      ? `₹${meta.cost_inr.toFixed(4)}`
      : meta.usage_source === 'estimated'
        ? 'no charge (offline mock)'
        : 'cost unavailable'
  return `${tokens} · ${latency} · ${cost}`
}

function AnswerDetails({ meta }: { meta: ChatResponse }) {
  return (
    <details className="group mt-2 rounded-lg border border-line bg-surface text-sm">
      <summary className="flex min-h-11 cursor-pointer items-center px-3 font-semibold text-primary">
        How this answer was produced <span className="ml-1 font-normal text-muted">(staff only)</span>
      </summary>
      <div className="space-y-2 border-t border-line px-3 py-3">
        {meta.sources.length > 0 ? (
          <div>
            <p className="mb-1 text-xs font-semibold text-muted">Sources used</p>
            <ul className="flex flex-wrap gap-1.5" aria-label="Knowledge base sources">
              {meta.sources.map((s) => (
                <li key={s.id}>
                  <Pill>
                    <span className="font-mono">{s.id}</span> {s.title}
                    {s.kind === 'policy' && <span className="text-muted">· policy</span>}
                  </Pill>
                </li>
              ))}
            </ul>
          </div>
        ) : (
          <p className="text-muted">No knowledge-base passages were used.</p>
        )}
        <p className="text-xs text-muted tabular-nums">{usageLine(meta)}</p>
        <p className="text-xs text-muted">
          {meta.provider} · {meta.model}
          {meta.cached && ' · cached answer'}
          {meta.provider_attempts > 1 && ` · ${meta.provider_attempts} attempts`}
          {meta.error && ` · error: ${meta.error}`}
        </p>
      </div>
    </details>
  )
}

function Bubble({ message }: { message: Message }) {
  const isUser = message.role === 'user'
  const route = message.meta && ROUTE_LABEL[message.meta.route]
  return (
    <li className={cx('flex gap-3', isUser && 'flex-row-reverse')}>
      <span
        className={cx(
          'grid size-8 shrink-0 place-items-center rounded-full',
          isUser ? 'bg-espresso text-white' : 'bg-primary-soft text-primary-strong',
        )}
        aria-hidden
      >
        {isUser ? <User className="size-4" /> : <Bot className="size-4" />}
      </span>
      <div className={cx('min-w-0 max-w-[85%]', isUser && 'text-right')}>
        <p className="sr-only">{isUser ? 'You said:' : 'Brew Buddy said:'}</p>
        <div
          className={cx(
            'inline-block whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-left text-sm leading-relaxed',
            isUser ? 'rounded-tr-sm bg-espresso text-white' : 'rounded-tl-sm border border-line bg-surface',
          )}
        >
          {message.text}
        </div>
        {message.meta && route && (
          <div className="mt-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <Pill className={route.className}>{route.label}</Pill>
              {message.meta.medical && message.meta.route !== 'medical_referral' && (
                <Pill className="bg-accent-soft text-accent ring-accent/30">
                  <ShieldCheck className="size-3.5" aria-hidden /> Health safety rule applied
                </Pill>
              )}
            </div>
            <AnswerDetails meta={message.meta} />
          </div>
        )}
      </div>
    </li>
  )
}

function ProviderStatus({ health }: { health: BrewBuddyHealth }) {
  if (health.provider_status === 'offline_mock') {
    return (
      <Pill className="bg-warn-soft text-warn ring-warn/30">
        <WifiOff className="size-3.5" aria-hidden /> Offline · mock provider
      </Pill>
    )
  }
  if (health.provider_status === 'degraded') {
    return (
      <Pill className="bg-error-soft text-error ring-error/30">Provider degraded · fallbacks likely</Pill>
    )
  }
  return (
    <Pill className="bg-primary-soft text-primary-strong ring-primary/30">
      {health.provider} · {health.model}
    </Pill>
  )
}

export function BrewBuddyPage() {
  const health = useBrewBuddyHealth()
  const chat = useChat()
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [lastQuestion, setLastQuestion] = useState<string | null>(null)
  const nextId = useRef(1)
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: 'end' })
  }, [messages, chat.isPending])

  const ask = (question: string) =>
    chat.mutate(question, {
      onSettled: () => {
        if (health.data && !health.data.mock_mode) void health.refetch()
      },
      onSuccess: (data) =>
        setMessages((m) => [
          ...m,
          { id: nextId.current++, role: 'assistant', text: data.answer, meta: data },
        ]),
    })

  const send = (text: string) => {
    const question = text.trim()
    if (!question || chat.isPending) return
    setLastQuestion(question)
    setMessages((m) => [...m, { id: nextId.current++, role: 'user', text: question }])
    setInput('')
    ask(question)
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    send(input)
  }

  const onKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault()
      send(input)
    }
  }

  const h = health.data

  return (
    <div className="mx-auto flex max-w-3xl flex-col">
      <header className="mb-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h1 className="text-2xl leading-tight text-espresso md:text-[1.875rem]">Brew Buddy</h1>
          {h && <ProviderStatus health={h} />}
        </div>
        <p className="mt-1 text-sm text-muted">
          Try customer questions here. Answers come only from the Daily Brew knowledge base
          {h ? ` (${h.kb_entries} entries)` : ''}; order-status and off-topic questions are handled without an
          AI call.
        </p>
      </header>

      {h?.mock_mode && (
        <Notice tone="warn" className="mb-4">
          Offline mock provider: answers are the best-matching knowledge-base passage, not a model response.
          No API calls or charges are made.
        </Notice>
      )}
      {h && !h.mock_mode && !h.api_key_configured && (
        <div className="mb-4">
          <ErrorState
            message={`No API key configured for ${h.provider}. Replies will use the safe fallback.`}
          />
        </div>
      )}
      {h && !h.mock_mode && (
        <p className="mb-4 text-xs text-muted tabular-nums">
          {h.daily_budget_inr > 0
            ? `Spent or reserved today ₹${h.spent_today_inr.toFixed(2)} of ₹${h.daily_budget_inr.toFixed(2)} daily budget.`
            : 'Daily budget disabled.'}
        </p>
      )}

      <section aria-label="Conversation" className="min-h-[18rem] flex-1" aria-live="polite">
        {messages.length === 0 ? (
          <div className="flex flex-col items-center py-10 text-center">
            <span className="mb-3 rounded-full bg-primary-soft p-3 text-primary-strong">
              <Bot className="size-6" aria-hidden />
            </span>
            <p className="text-sm font-semibold">Ask Brew Buddy a customer question</p>
            <p className="mt-1 text-sm text-muted">Or try one of these:</p>
            <div className="mt-4 flex flex-wrap justify-center gap-2">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => send(s)}
                  className="min-h-11 rounded-full border border-line-strong bg-surface px-4 text-sm hover:bg-sunken"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <ol className="space-y-5 pb-4">
            {messages.map((m) => (
              <Bubble key={m.id} message={m} />
            ))}
          </ol>
        )}
        {chat.isPending && (
          <p role="status" className="flex items-center gap-2 pb-4 text-sm text-muted">
            <Loader2 className="size-4 animate-spin motion-reduce:animate-none" aria-hidden /> Brew Buddy is
            thinking…
          </p>
        )}
        {chat.isError && (
          <div className="pb-4">
            <ErrorState
              message={chat.error.message}
              onRetry={lastQuestion ? () => ask(lastQuestion) : undefined}
            />
          </div>
        )}
        <div ref={endRef} />
      </section>

      <form
        onSubmit={onSubmit}
        className="sticky bottom-0 -mx-4 border-t border-line bg-canvas px-4 pt-3 pb-4 sm:mx-0 sm:px-0"
      >
        <label htmlFor="chat-input" className="sr-only">
          Message Brew Buddy
        </label>
        <div className="flex items-end gap-2">
          <textarea
            id="chat-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={onKeyDown}
            rows={Math.min(6, Math.max(2, input.split('\n').length))}
            placeholder="Type a customer question (English or Hinglish)…"
            maxLength={1000}
            aria-describedby="chat-hint"
            className="min-h-11 w-full min-w-0 resize-none rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm placeholder:text-muted"
          />
          <Button type="submit" disabled={!input.trim() || chat.isPending} aria-label="Send message">
            <SendHorizontal className="size-4" aria-hidden />
            <span className="hidden sm:inline">Send</span>
          </Button>
        </div>
        <p id="chat-hint" className="mt-1 text-xs text-muted">
          Enter to send · Shift+Enter for a new line
        </p>
      </form>
    </div>
  )
}
