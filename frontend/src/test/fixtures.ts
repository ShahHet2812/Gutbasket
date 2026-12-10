import type {
  BrewBuddyHealth,
  ChatResponse,
  DashboardStats,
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
  created_at: '2026-11-25T09:05:00',
  status: 'packed',
  courier: null,
  awb: null,
  pincode: '560034',
  items: 'Instant Coffee x3',
  total: 747,
  is_delayed: false,
  days_since_created: 2,
  missing_tracking: false,
  ...overrides,
})

export const ashaOrders: Order[] = [
  order(),
  order({
    order_id: 'DB10231',
    created_at: '2026-11-20T10:12:00',
    status: 'shipped',
    courier: 'Delhivery',
    awb: 'DL883201',
    items: 'Cold Brew 6-pack x1',
    total: 540,
    is_delayed: true,
    days_since_created: 7,
  }),
]

export const searchResult = (overrides: Partial<OrderSearchResponse> = {}): OrderSearchResponse => ({
  query: '9876500011',
  search_type: 'phone',
  found: true,
  matched_order_id: null,
  customer: {
    phone: '9876500011',
    name: 'Asha R',
    total_orders: 2,
    open_tickets: 2,
    has_multiple_open_tickets: true,
  },
  orders: ashaOrders,
  message: null,
  ...overrides,
})

export const emptySearch: OrderSearchResponse = {
  query: 'DB99999',
  search_type: 'order_id',
  found: false,
  matched_order_id: null,
  customer: null,
  orders: [],
  message: 'No orders found for order id DB99999.',
}

export const stats: DashboardStats = {
  as_of: '2026-11-27T18:00:00',
  total_orders: 1000,
  orders_packed: 19,
  orders_shipped: 77,
  orders_delivered: 841,
  orders_returned: 63,
  delayed_shipments: 58,
  shipped_missing_tracking: 7,
  orders_requiring_attention: 58,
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

export const ticket: Ticket = {
  ticket_id: 'T501',
  customer_phone: '9876500011',
  customer_name: 'Asha R',
  created_at: '2026-11-26T11:00:00',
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
}

export const chatAnswer: ChatResponse = {
  answer: 'Mix 1 part coarse-ground coffee with 8 parts cold water and steep 12–16 hours.',
  route: 'llm',
  sources: [{ id: 'kb-002', title: 'Making Cold Brew at Home', score: 11.7 }],
  llm_called: true,
  cached: false,
  medical: false,
  input_tokens: 420,
  output_tokens: 40,
  usage_source: 'estimated',
  latency_s: 0.01,
  cost_usd: 0.00006,
  cost_inr: 0.0053,
  provider: 'mock',
  model: 'gemini-2.5-flash-lite',
  error: null,
}
