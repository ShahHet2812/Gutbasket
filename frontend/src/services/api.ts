import type {
  Analytics,
  AppSettings,
  BrewBuddyHealth,
  BudgetHold,
  ChatResponse,
  CursorPage,
  DashboardStats,
  EvalComparison,
  Me,
  MultiOpenCustomer,
  Order,
  OrderSearchResponse,
  Page,
  SearchType,
  SuggestedReply,
  Ticket,
  TicketStatusFilter,
} from '../types/api'

export type OrderFlag = 'delayed' | 'dispatch-unknown' | 'missing-tracking'

const BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? ''

export class ApiError extends Error {
  readonly status: number
  readonly code: string

  constructor(status: number, code: string, message: string) {
    super(message)
    this.status = status
    this.code = code
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${BASE}/api${path}`, {
      ...init,
      headers: { 'Content-Type': 'application/json', ...init?.headers },
    })
  } catch {
    throw new ApiError(0, 'network_error', 'Cannot reach the server. Is the backend running?')
  }
  if (!response.ok) {
    let code = 'http_error'
    let message = `Request failed (${response.status})`
    try {
      const body = await response.json()
      code = body?.error?.code ?? code
      message = body?.error?.message ?? message
    } catch {
      // Non-JSON error body: keep the generic message.
    }
    throw new ApiError(response.status, code, message)
  }
  return (await response.json()) as T
}

const qs = (params: Record<string, string | number | undefined>) => {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== '') search.set(key, String(value))
  }
  const s = search.toString()
  return s ? `?${s}` : ''
}

export const api = {
  me: () => request<Me>('/me'),
  dashboardStats: () => request<DashboardStats>('/dashboard/stats'),
  analytics: (days = 30) => request<Analytics>(`/dashboard/analytics${qs({ days })}`),
  holds: () => request<BudgetHold[]>('/brew-buddy/holds'),
  reconcile: ({ id, actual }: { id: string; actual: number }) =>
    request<{ id: string; actual_inr: number }>(`/brew-buddy/holds/${encodeURIComponent(id)}/reconcile`, {
      method: 'POST',
      body: JSON.stringify({ actual_inr: actual, provider_verified: true }),
    }),
  settings: () => request<AppSettings>('/settings'),

  searchOrders: (q: string, type: SearchType = 'auto', cursor?: string) =>
    request<OrderSearchResponse>(`/orders/search${qs({ q, type, cursor })}`),
  flaggedOrders: (flag: OrderFlag, cursor?: string, limit = 10) =>
    request<CursorPage<Order>>(`/orders/flags/${flag}${qs({ cursor, limit })}`),

  tickets: (status: TicketStatusFilter, opts: { cursor?: string; phone?: string; limit?: number } = {}) =>
    request<CursorPage<Ticket>>(
      `/tickets${qs({ status, phone: opts.phone, cursor: opts.cursor, limit: opts.limit ?? 25 })}`,
    ),
  ticket: (id: string) => request<Ticket>(`/tickets/${encodeURIComponent(id)}`),
  suggestedReply: (id: string) =>
    request<SuggestedReply>(`/tickets/${encodeURIComponent(id)}/suggested-reply`),
  multipleOpen: (page = 1, pageSize = 10) =>
    request<Page<MultiOpenCustomer>>(`/tickets/flags/multiple-open${qs({ page, page_size: pageSize })}`),

  chat: (message: string) =>
    request<ChatResponse>('/brew-buddy/chat', { method: 'POST', body: JSON.stringify({ message }) }),
  brewBuddyHealth: () => request<BrewBuddyHealth>('/brew-buddy/health'),
  evaluationResults: () => request<EvalComparison>('/evaluation/results'),
}
