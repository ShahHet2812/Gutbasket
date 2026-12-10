export type SearchType = 'auto' | 'phone' | 'order_id' | 'awb'
export type OrderStatus = 'packed' | 'shipped' | 'delivered' | 'returned' | (string & {})

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  pages: number
}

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
  is_delayed: boolean
  days_since_created: number
  missing_tracking: boolean
}

export interface CustomerSummary {
  phone: string
  name: string
  total_orders: number
  open_tickets: number
  has_multiple_open_tickets: boolean
}

export interface OrderSearchResponse {
  query: string
  search_type: Exclude<SearchType, 'auto'>
  found: boolean
  matched_order_id: string | null
  customer: CustomerSummary | null
  orders: Order[]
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
  total_orders: number
  orders_packed: number
  orders_shipped: number
  orders_delivered: number
  orders_returned: number
  delayed_shipments: number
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
  delayed_threshold_days: number
  llm_provider: string
  llm_model: string
  api_key_configured: boolean
  retrieval_top_k: number
  retrieval_min_score: number
  cache_enabled: boolean
  kb_entries: number
  eval_api_enabled: boolean
}

export type ChatRoute = 'llm' | 'order_handover' | 'out_of_scope' | 'error_fallback'

export interface ChatResponse {
  answer: string
  route: ChatRoute
  sources: { id: string; title: string; score: number }[]
  llm_called: boolean
  cached: boolean
  medical: boolean
  input_tokens: number
  output_tokens: number
  usage_source: 'provider' | 'estimated' | 'none'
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
}

export interface EvalSummary {
  questions: number
  llm_calls: number
  errors: number
  usage_sources: string[]
  avg_input_tokens: number | null
  avg_output_tokens: number | null
  avg_latency_s: number | null
  cost_per_1000_usd: number | null
  cost_per_1000_inr: number | null
  good_answers: number | null
  graded: number
}

export interface EvalComparison {
  run_id: string
  generated_at: string
  is_live_benchmark: boolean
  provider: string
  model: string
  baseline: EvalSummary
  optimized: EvalSummary
  change_pct: Record<string, number | null>
  notes: string[]
}
