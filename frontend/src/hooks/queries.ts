import { keepPreviousData, useMutation, useQuery } from '@tanstack/react-query'

import { api } from '../services/api'
import type { SearchType } from '../types/api'

export const useDashboardStats = () =>
  useQuery({ queryKey: ['dashboard', 'stats'], queryFn: api.dashboardStats })

export const useAnalytics = (days = 30) =>
  useQuery({ queryKey: ['dashboard', 'analytics', days], queryFn: () => api.analytics(days) })

export const useAppSettings = () => useQuery({ queryKey: ['settings'], queryFn: api.settings })

export const useOrderSearch = (q: string, type: SearchType) =>
  useQuery({
    queryKey: ['orders', 'search', q, type],
    queryFn: () => api.searchOrders(q, type),
    enabled: q.trim().length > 0,
    retry: false,
  })

export const useDelayedOrders = (page: number, pageSize = 10) =>
  useQuery({
    queryKey: ['orders', 'delayed', page, pageSize],
    queryFn: () => api.delayedOrders(page, pageSize),
    placeholderData: keepPreviousData,
  })

export const useTickets = (status: 'open' | 'closed' | 'all', page: number) =>
  useQuery({
    queryKey: ['tickets', status, page],
    queryFn: () => api.tickets(status, page),
    placeholderData: keepPreviousData,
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
