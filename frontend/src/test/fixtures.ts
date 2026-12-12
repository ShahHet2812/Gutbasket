import type {
  AppSettings,
  BrewBuddyHealth,
  ChatResponse,
  CursorPage,
  DashboardStats,
  EvalComparison,
  EvalSummary,
  Me,
  Order,
  OrderSearchResponse,
  Page,
  SuggestedReply,
  Ticket,
} from '../types/api'

export const order = (overrides: Partial<Order> = {}): Order => ({
  order_id: 'DB10233',
  customer_phone: '9876500011',
  customer_name: 'Asha R',
  created_at: '2026-11-25T09:05:00+05:30',
  status: 'packed',
  courier: null,
  awb: null,
  pincode: '560034',
  items: 'Instant Coffee x3',
  total: 747,
  shipped_at: null,
  delay_state: 'not_in_transit',
  is_delayed: false,
  is_delay_estimated: false,
  days_since_created: 2,
  days_since_shipped: null,
  missing_tracking: false,
  ...overrides,
})

export const delayedOrder = order({
  order_id: 'DB10231',
  created_at: '2026-11-18T10:12:00+05:30',
  status: 'shipped',
  courier: 'Delhivery',
  awb: 'DL883201',
  items: 'Cold Brew 6-pack x1',
  total: 540,
  shipped_at: '2026-11-19T17:00:00+05:30',
  delay_state: 'delayed',
  is_delayed: true,
  days_since_created: 9,
  days_since_shipped: 8,
})

export const ashaOrders: Order[] = [order(), delayedOrder]

export const searchResult = (overrides: Partial<OrderSearchResponse> = {}): OrderSearchResponse => ({
  query: '9876500011',
  search_type: 'phone',
  found: true,
  matched_order_id: null,
  matched_order: null,
  next_cursor: null,
  latest_order_id: 'DB10233',
  customer: {
    phone: '9876500011',
    name: 'Asha R',
    total_orders: 2,
    open_tickets: 2,
    has_multiple_open_tickets: true,
  },
  orders: ashaOrders,
  ambiguous: false,
  candidates: [],
  message: null,
  ...overrides,
})

export const emptySearch: OrderSearchResponse = {
  query: 'DB99999',
  search_type: 'order_id',
  found: false,
  matched_order_id: null,
  matched_order: null,
  next_cursor: null,
  latest_order_id: null,
  customer: null,
  orders: [],
  ambiguous: false,
  candidates: [],
  message: 'No orders found for order id DB99999.',
}

export const stats: DashboardStats = {
  as_of: '2026-11-27T18:00:00+05:30',
  delayed_threshold_days: 7,
  total_orders: 1000,
  orders_packed: 19,
  orders_shipped: 77,
  orders_delivered: 841,
  orders_returned: 63,
  delayed_shipments: 41,
  dispatch_date_unavailable: 4,
  shipped_missing_tracking: 7,
  orders_requiring_attention: 50,
  open_tickets: 111,
  customers_with_multiple_open_tickets: 19,
}

export const page = <T>(items: T[]): Page<T> => ({
  items,
  total: items.length,
  page: 1,
  page_size: 20,
  pages: 1,
})

export const cursorPage = <T>(
  items: T[],
  next_cursor: string | null = null,
  total = items.length,
): CursorPage<T> => ({
  items,
  total,
  limit: 25,
  next_cursor,
})

export const ticket: Ticket = {
  ticket_id: 'T501',
  customer_phone: '9876500011',
  customer_name: 'Asha R',
  created_at: '2026-11-26T11:00:00+05:30',
  channel: 'whatsapp',
  message: 'where is my order??',
  status: 'open',
  open_ticket_count: 2,
  has_multiple_open_tickets: true,
  latest_order: ashaOrders[0],
}

export const reply: SuggestedReply = {
  ticket_id: 'T501',
  ticket_status: 'open',
  customer_name: 'Asha R',
  latest_order: ashaOrders[0],
  reply_type: 'packed',
  reply: 'Hi Asha,\n\nRegarding order DB10233: Your order has been packed and is getting ready for dispatch.',
  warnings: [],
}

export const health: BrewBuddyHealth = {
  provider: 'mock',
  model: 'gemini-2.5-flash-lite',
  api_key_configured: true,
  kb_entries: 23,
  cache_enabled: true,
  mock_mode: true,
  provider_status: 'offline_mock',
  daily_budget_inr: 50,
  spent_today_inr: 0,
}

export const chatAnswer: ChatResponse = {
  answer: 'Mix 1 part coarse-ground coffee with 8 parts cold water and steep 12–16 hours.',
  route: 'llm',
  sources: [{ id: 'kb-002', title: 'Making Cold Brew at Home', score: 11.7, kind: 'retrieved' }],
  llm_called: true,
  cached: false,
  medical: false,
  provider_attempts: 1,
  retries: 0,
  input_tokens: 420,
  output_tokens: 40,
  usage_source: 'estimated',
  latency_s: 0.01,
  cost_usd: null,
  cost_inr: null,
  provider: 'mock',
  model: 'gemini-2.5-flash-lite',
  error: null,
}

export const me: Me = {
  email: 'demo.agent@dailybrew.example',
  roles: ['admin', 'agent'],
  demo: true,
  logout_url: null,
}

export const settings: AppSettings = {
  app_env: 'test',
  as_of: stats.as_of,
  clock_pinned: true,
  timezone: 'Asia/Kolkata',
  delayed_threshold_days: 7,
  llm_provider: 'mock',
  llm_model: 'gemini-2.5-flash-lite',
  api_key_configured: false,
  retrieval_top_k: 3,
  retrieval_min_score: 3,
  cache_enabled: true,
  kb_entries: 23,
  eval_api_enabled: false,
  auth_mode: 'none',
  llm_daily_budget_inr: 50,
  chat_rate_limit_per_minute: 20,
  schema_revision: '0002',
  schema_head: '0002',
}

const summary = (overrides: Partial<EvalSummary> = {}): EvalSummary => ({
  questions: 15,
  provider_attempts: 15,
  provider_successes: 15,
  retries: 0,
  intentional_skips: 0,
  cache_hits: 0,
  failures: 0,
  unknown_usage: 0,
  mean_input_tokens: 2388.3,
  mean_output_tokens: null,
  mean_latency_s: null,
  latency_n: 15,
  inr_per_1000: null,
  usd_per_1000: null,
  good_answers: null,
  ...overrides,
})

export const mockComparison: EvalComparison = {
  schema_version: 2,
  run_id: 'abc123def456',
  kind: 'mock',
  is_live_benchmark: false,
  status: 'complete',
  incomplete_reasons: [],
  generated_at: '2026-12-12T10:00:00+00:00',
  started_at: '2026-12-12T10:00:00+00:00',
  revision: 'deadbee',
  provider: 'mock',
  model: 'gemini-2.5-flash-lite',
  usage_basis: 'estimated (~4 characters per token)',
  baseline: summary(),
  optimized: summary({
    mean_input_tokens: 350.7,
    provider_attempts: 9,
    provider_successes: 9,
    intentional_skips: 6,
  }),
  quality: { status: 'pending', problems: [] },
  verdict: {
    claim_allowed: false,
    cheaper: null,
    not_worse: null,
    summary:
      'Offline mock rehearsal: input tokens are estimates of the prompts built; no cost, latency or quality claim is made.',
  },
  savings_pct: null,
  per_question: [
    {
      id: 1,
      question: 'How do I make cold brew at home?',
      category: 'Brewing',
      optimized_route: 'llm',
      baseline_input_tokens: 2390,
      optimized_input_tokens: 410,
      baseline_grade: null,
      optimized_grade: null,
    },
  ],
  notes: ['NOT A LIVE BENCHMARK: offline mock provider.'],
}
