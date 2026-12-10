import { BookOpen, Bot, Info, Loader2, SendHorizontal, ShieldCheck, User } from 'lucide-react'
import { useEffect, useRef, useState, type FormEvent } from 'react'

import { Pill } from '../components/badges'
import { Button, Card, ErrorState } from '../components/ui'
import { cx } from '../utils/cx'
import { useBrewBuddyHealth, useChat } from '../hooks/queries'
import type { ChatResponse, ChatRoute } from '../types/api'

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
    className: 'bg-emerald-50 text-emerald-800 ring-emerald-200',
  },
  order_handover: {
    label: 'Handed to support · no AI call',
    className: 'bg-sky-50 text-sky-800 ring-sky-200',
  },
  out_of_scope: { label: 'Out of scope · no AI call', className: 'bg-ink-100 text-ink-700 ring-ink-200' },
  error_fallback: {
    label: 'Fallback reply · AI unavailable',
    className: 'bg-amber-50 text-amber-800 ring-amber-200',
  },
}

function AssistantMeta({ meta }: { meta: ChatResponse }) {
  const route = ROUTE_LABEL[meta.route]
  return (
    <div className="mt-2 space-y-2">
      <div className="flex flex-wrap items-center gap-1.5">
        <Pill className={route.className}>{route.label}</Pill>
        {meta.medical && (
          <Pill className="bg-violet-50 text-violet-800 ring-violet-200">
            <ShieldCheck className="size-3.5" aria-hidden /> Health safety rule applied
          </Pill>
        )}
        {meta.cached && <Pill>Cached answer</Pill>}
      </div>
      {meta.sources.length > 0 && (
        <div>
          <p className="mb-1 flex items-center gap-1 text-xs font-medium text-ink-500">
            <BookOpen className="size-3.5" aria-hidden /> Sources used
          </p>
          <ul className="flex flex-wrap gap-1.5" aria-label="Knowledge base sources">
            {meta.sources.map((s) => (
              <li key={s.id}>
                <Pill>
                  <span className="font-mono">{s.id}</span> {s.title}
                </Pill>
              </li>
            ))}
          </ul>
        </div>
      )}
      {meta.llm_called && (
        <p className="text-xs text-ink-400">
          {meta.input_tokens} in / {meta.output_tokens} out tokens
          {meta.usage_source === 'estimated' ? ' (estimated)' : ''} · {meta.latency_s}s
          {meta.cost_inr !== null ? ` · ₹${meta.cost_inr.toFixed(4)}` : ''}
        </p>
      )}
    </div>
  )
}

function Bubble({ message }: { message: Message }) {
  const isUser = message.role === 'user'
  return (
    <li className={cx('flex gap-3', isUser && 'flex-row-reverse')}>
      <span
        className={cx(
          'grid size-8 shrink-0 place-items-center rounded-full',
          isUser ? 'bg-ink-900 text-white' : 'bg-brew-100 text-brew-700',
        )}
        aria-hidden
      >
        {isUser ? <User className="size-4" /> : <Bot className="size-4" />}
      </span>
      <div className={cx('max-w-[85%] min-w-0', isUser && 'text-right')}>
        <p className="sr-only">{isUser ? 'You said:' : 'Brew Buddy said:'}</p>
        <div
          className={cx(
            'inline-block whitespace-pre-wrap rounded-2xl px-4 py-2.5 text-left text-sm leading-relaxed',
            isUser
              ? 'rounded-tr-sm bg-ink-900 text-white'
              : 'rounded-tl-sm border border-ink-200 bg-white text-ink-800',
          )}
        >
          {message.text}
        </div>
        {message.meta && <AssistantMeta meta={message.meta} />}
      </div>
    </li>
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
    endRef.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' })
  }, [messages, chat.isPending])

  const send = (text: string) => {
    const question = text.trim()
    if (!question || chat.isPending) return
    setLastQuestion(question)
    setMessages((m) => [...m, { id: nextId.current++, role: 'user', text: question }])
    setInput('')
    chat.mutate(question, {
      onSuccess: (data) =>
        setMessages((m) => [
          ...m,
          { id: nextId.current++, role: 'assistant', text: data.answer, meta: data },
        ]),
    })
  }

  const retry = () => {
    if (!lastQuestion) return
    chat.mutate(lastQuestion, {
      onSuccess: (data) =>
        setMessages((m) => [
          ...m,
          { id: nextId.current++, role: 'assistant', text: data.answer, meta: data },
        ]),
    })
  }

  const onSubmit = (e: FormEvent) => {
    e.preventDefault()
    send(input)
  }

  return (
    <div className="flex flex-col">
      <header className="mb-4 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink-900">Brew Buddy</h1>
          <p className="mt-1 max-w-2xl text-sm text-ink-500">
            The customer assistant, answering only from the Daily Brew knowledge base. Order-status and
            off-topic questions are handled without an AI call.
          </p>
        </div>
        {health.data && (
          <Pill>
            {health.data.provider} · {health.data.model} · {health.data.kb_entries} KB entries
          </Pill>
        )}
      </header>

      {health.data?.mock_mode && (
        <div className="mb-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
          <p>
            Offline mock provider: AI answers are the top retrieved knowledge-base passage, not a model
            response. Set <code className="font-mono">LLM_PROVIDER=gemini</code> and an API key in{' '}
            <code className="font-mono">backend/.env</code> for real answers.
          </p>
        </div>
      )}
      {health.data && !health.data.api_key_configured && (
        <div className="mb-4">
          <ErrorState
            message={`No API key configured for ${health.data.provider}. Replies will use the safe fallback.`}
          />
        </div>
      )}

      <Card className="flex min-h-[28rem] flex-col">
        <div className="flex-1 overflow-y-auto p-4 sm:p-6" aria-live="polite">
          {messages.length === 0 ? (
            <div className="flex h-full flex-col items-center justify-center py-8 text-center">
              <span className="mb-3 rounded-full bg-brew-100 p-3 text-brew-700">
                <Bot className="size-6" aria-hidden />
              </span>
              <p className="text-sm font-medium text-ink-800">Ask Brew Buddy a customer question</p>
              <p className="mt-1 text-sm text-ink-500">Try one of these:</p>
              <div className="mt-4 flex max-w-xl flex-wrap justify-center gap-2">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    type="button"
                    onClick={() => send(s)}
                    className="rounded-full border border-ink-200 bg-white px-3 py-1.5 text-sm text-ink-700 hover:border-brew-300 hover:bg-brew-50"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <ol className="space-y-5" aria-label="Conversation">
              {messages.map((m) => (
                <Bubble key={m.id} message={m} />
              ))}
            </ol>
          )}
          {chat.isPending && (
            <p role="status" className="mt-4 flex items-center gap-2 text-sm text-ink-500">
              <Loader2 className="size-4 animate-spin" aria-hidden /> Brew Buddy is thinking…
            </p>
          )}
          {chat.isError && (
            <div className="mt-4">
              <ErrorState message={chat.error.message} onRetry={retry} />
            </div>
          )}
          <div ref={endRef} />
        </div>

        <form onSubmit={onSubmit} className="flex gap-2 border-t border-ink-100 p-3 sm:p-4">
          <label htmlFor="chat-input" className="sr-only">
            Message Brew Buddy
          </label>
          <input
            id="chat-input"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Type a customer question (English or Hinglish)…"
            maxLength={1000}
            autoComplete="off"
            className="min-w-0 flex-1 rounded-lg border border-ink-200 bg-white px-3 py-2 text-sm placeholder:text-ink-400"
          />
          <Button type="submit" disabled={!input.trim() || chat.isPending} aria-label="Send message">
            <SendHorizontal className="size-4" aria-hidden />
            <span className="hidden sm:inline">Send</span>
          </Button>
        </form>
      </Card>
    </div>
  )
}
