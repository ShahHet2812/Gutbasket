import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'

import { api, type OrderFlag } from '../services/api'
import type { CursorPage, SearchType, TicketStatusFilter } from '../types/api'

const nextCursor = <T>(last: CursorPage<T>) => last.next_cursor ?? undefined

export const useMe = () => useQuery({ queryKey: ['me'], queryFn: api.me, staleTime: Infinity })

export const useDashboardStats = () =>
  useQuery({ queryKey: ['dashboard', 'stats'], queryFn: api.dashboardStats })

export const useAnalytics = (days = 30) =>
  useQuery({ queryKey: ['dashboard', 'analytics', days], queryFn: () => api.analytics(days) })

export const useAppSettings = () => useQuery({ queryKey: ['settings'], queryFn: api.settings })

export const useOrderSearch = (q: string, type: SearchType) =>
  useInfiniteQuery({
    queryKey: ['orders', 'search', q, type],
    queryFn: ({ pageParam }) => api.searchOrders(q, type, pageParam),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
    enabled: q.trim().length > 0,
    retry: false,
  })

export const useFlaggedOrders = (flag: OrderFlag, limit = 10) =>
  useInfiniteQuery({
    queryKey: ['orders', 'flags', flag, limit],
    queryFn: ({ pageParam }) => api.flaggedOrders(flag, pageParam, limit),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: nextCursor,
  })

export const useTickets = (status: TicketStatusFilter, phone?: string) =>
  useInfiniteQuery({
    queryKey: ['tickets', status, phone ?? null],
    queryFn: ({ pageParam }) => api.tickets(status, { cursor: pageParam, phone }),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: nextCursor,
  })

export const useTicket = (id: string | null) =>
  useQuery({ queryKey: ['ticket', id], queryFn: () => api.ticket(id!), enabled: !!id })

export const useSuggestedReply = (id: string | null) =>
  useQuery({
    queryKey: ['ticket', id, 'reply'],
    queryFn: () => api.suggestedReply(id!),
    enabled: !!id,
  })

export const useMultipleOpen = (page = 1, pageSize = 10) =>
  useQuery({
    queryKey: ['tickets', 'multiple-open', page, pageSize],
    queryFn: () => api.multipleOpen(page, pageSize),
  })

export const useBrewBuddyHealth = () =>
  useQuery({ queryKey: ['brew-buddy', 'health'], queryFn: api.brewBuddyHealth })

export const useEvaluationResults = () =>
  useQuery({ queryKey: ['evaluation'], queryFn: api.evaluationResults, retry: false })

export const useChat = () => useMutation({ mutationFn: (message: string) => api.chat(message) })

export const useBudgetHolds = () => useQuery({ queryKey: ['holds'], queryFn: api.holds })
export function useReconcile(onRecorded: () => void) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: api.reconcile,
    retry: false,
    onSuccess: async () => {
      onRecorded()
      await Promise.all([
        client.invalidateQueries({ queryKey: ['holds'] }),
        client.invalidateQueries({ queryKey: ['brew-buddy', 'health'] }),
      ])
    },
  })
}
