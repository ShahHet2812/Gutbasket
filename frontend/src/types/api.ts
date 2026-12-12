export type SearchType = 'auto' | 'phone' | 'order_id' | 'awb'
export type OrderStatus = 'packed' | 'shipped' | 'delivered' | 'returned' | (string & {})
export type TicketStatusFilter = 'open' | 'closed' | 'all'

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface CursorPage<T> {
  items: T[]
  total: number
  limit: number
  next_cursor: string | null
}

/** delayed: dispatched more than the threshold ago and still in transit. */
export type DelayState = 'delayed' | 'in_transit' | 'dispatch_unknown' | 'not_in_transit'

export interface Order {
  order_id: string
  customer_phone: string
  customer_name: string
  created_at: string
  status: OrderStatus
  courier: string | null
  awb: string | null
  pincode: string
  items: string
  total: number
  shipped_at: string | null
  delay_state: DelayState
  is_delayed: boolean
  is_delay_estimated: boolean
  days_since_created: number
  days_since_shipped: number | null
  missing_tracking: boolean
}

export interface CustomerSummary {
  phone: string
  name: string
  total_orders: number
  open_tickets: number
  has_multiple_open_tickets: boolean
}

export interface AwbCandidate {
  order_id: string
  customer_name: string
  phone_last4: string
  created_at: string
  status: OrderStatus
  courier: string | null
}

export interface OrderSearchResponse {
  query: string
  search_type: Exclude<SearchType, 'auto'>
  found: boolean
  matched_order_id: string | null
  matched_order: Order | null
  next_cursor: string | null
  latest_order_id: string | null
  customer: CustomerSummary | null
  orders: Order[]
  ambiguous: boolean
  candidates: AwbCandidate[]
  message: string | null
}

export interface Ticket {
  ticket_id: string
  customer_phone: string
  customer_name: string | null
  created_at: string
  channel: string
  message: string
  status: string
  open_ticket_count: number
  has_multiple_open_tickets: boolean
  latest_order: Order | null
}

export type ReplyType =
  'packed' | 'shipped' | 'shipped_missing_tracking' | 'delivered' | 'returned' | 'no_order' | 'unknown_status'

export interface SuggestedReply {
  ticket_id: string
  ticket_status: string
  customer_name: string | null
  latest_order: Order | null
  reply_type: ReplyType
  reply: string
  warnings: string[]
}

export interface MultiOpenCustomer {
  customer_phone: string
  customer_name: string | null
  open_ticket_count: number
  ticket_ids: string[]
  last_ticket_at: string
}

export interface DashboardStats {
  as_of: string
  delayed_threshold_days: number
  total_orders: number
  orders_packed: number
  orders_shipped: number
  orders_delivered: number
  orders_returned: number
  delayed_shipments: number
  dispatch_date_unavailable: number
  shipped_missing_tracking: number
  orders_requiring_attention: number
  open_tickets: number
  customers_with_multiple_open_tickets: number
}

export interface LabelCount {
  label: string
  count: number
}

export interface Analytics {
  as_of: string
  status_breakdown: LabelCount[]
  courier_breakdown: LabelCount[]
  ticket_channels: LabelCount[]
  daily_orders: LabelCount[]
  revenue_excluding_returns: number
}

export interface AppSettings {
  app_env: string
  as_of: string
  clock_pinned: boolean
  timezone: string
  delayed_threshold_days: number
  llm_provider: string
  llm_model: string
  api_key_configured: boolean
  retrieval_top_k: number
  retrieval_min_score: number
  cache_enabled: boolean
  kb_entries: number
  eval_api_enabled: boolean
  auth_mode: string
  llm_daily_budget_inr: number
  chat_rate_limit_per_minute: number
  schema_revision: string | null
  schema_head: string
}

export interface Me {
  email: string
  roles: string[]
  demo: boolean
  logout_url: string | null
}

export type ChatRoute =
  'llm' | 'order_handover' | 'medical_referral' | 'out_of_scope' | 'error_fallback' | 'budget_exhausted'

export interface ChatSource {
  id: string
  title: string
  score: number
  kind: 'retrieved' | 'policy'
}

export interface ChatResponse {
  answer: string
  route: ChatRoute
  sources: ChatSource[]
  llm_called: boolean
  cached: boolean
  medical: boolean
  provider_attempts: number
  retries: number
  input_tokens: number | null
  output_tokens: number | null
  usage_source: 'provider' | 'estimated' | 'none' | 'unknown'
  latency_s: number
  cost_usd: number | null
  cost_inr: number | null
  provider: string
  model: string
  error: string | null
}

export interface BrewBuddyHealth {
  provider: string
  model: string
  api_key_configured: boolean
  kb_entries: number
  cache_enabled: boolean
  mock_mode: boolean
  provider_status: 'ok' | 'degraded' | 'offline_mock'
  daily_budget_inr: number
  spent_today_inr: number
}

export interface EvalSummary {
  questions: number
  provider_attempts: number
  provider_successes: number
  retries: number
  intentional_skips: number
  cache_hits: number
  failures: number
  unknown_usage: number
  mean_input_tokens: number | null
  mean_output_tokens: number | null
  mean_latency_s: number | null
  latency_n: number
  inr_per_1000: number | null
  usd_per_1000: number | null
  good_answers: number | null
}

export type Grade = 'good' | 'bad'

export interface EvalQuestionRow {
  id: number
  question: string
  category: string | null
  optimized_route: ChatRoute
  baseline_input_tokens: number | null
  optimized_input_tokens: number | null
  baseline_grade: Grade | null
  optimized_grade: Grade | null
}

export interface EvalQuality {
  status: 'pending' | 'complete'
  problems: string[]
  regressions?: number[]
  critical_regressions?: number[]
  improvements?: number[]
}

export interface EvalVerdict {
  claim_allowed: boolean
  cheaper: boolean | null
  not_worse: boolean | null
  summary: string
}

export interface EvalComparison {
  schema_version: number
  run_id: string
  kind: 'live' | 'mock'
  is_live_benchmark: boolean
  status: 'complete' | 'incomplete'
  incomplete_reasons: string[]
  generated_at: string
  started_at: string
  revision: string | null
  provider: string
  model: string
  usage_basis: string
  baseline: EvalSummary
  optimized: EvalSummary
  quality: EvalQuality
  verdict: EvalVerdict
  savings_pct: number | null
  per_question: EvalQuestionRow[]
  notes: string[]
}

export interface BudgetHold {
  id: string
  reserved_at: string
  reserved_inr: number
}
