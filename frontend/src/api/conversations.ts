import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest } from './client'

export interface Citation {
  document_id: string
  filename: string
  /** The document's own words, checked by the server. */
  quote: string
  passage_position: number
  page: number | null
  heading: string | null
}

export interface Turn {
  id: string
  conversation_id: string
  question: string
  /** Empty when the documents did not contain an answer. */
  claims: { text: string; citations: Citation[] }[]
  complete: boolean
  created_at: string
}

export interface ConversationSummary {
  id: string
  knowledge_base_id: string
  title: string
  created_at: string
  updated_at: string
}

export interface Conversation extends ConversationSummary {
  turns: Turn[]
}

const keys = {
  lists: ['conversations', 'list'] as const,
  list: (kbId: string) => ['conversations', 'list', kbId] as const,
  history: (search: string) => ['conversations', 'list', 'history', search] as const,
  detail: (id: string) => ['conversations', 'detail', id] as const,
}

export function useConversations(kbId: string) {
  return useQuery({
    queryKey: keys.list(kbId),
    queryFn: ({ signal }) =>
      apiRequest<ConversationSummary[]>(`/conversations?knowledge_base_id=${kbId}`, { signal }),
  })
}

const HISTORY_PAGE = 30

/** Conversations from every knowledge base, the latest first. */
export function useHistory(search: string) {
  return useInfiniteQuery({
    queryKey: keys.history(search),
    queryFn: ({ pageParam, signal }) => {
      const params = new URLSearchParams({ limit: String(HISTORY_PAGE), offset: String(pageParam) })
      if (search) params.set('containing', search)
      return apiRequest<ConversationSummary[]>(`/conversations?${params}`, { signal })
    },
    initialPageParam: 0,
    getNextPageParam: (last, pages) =>
      last.length < HISTORY_PAGE ? undefined : pages.length * HISTORY_PAGE,
  })
}

export function useConversation(id: string) {
  return useQuery({
    queryKey: keys.detail(id),
    queryFn: ({ signal }) => apiRequest<Conversation>(`/conversations/${id}`, { signal }),
  })
}

/** Ask a question, in a new conversation unless an ID is given. */
export function useAsk(kbId: string, conversationId?: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (question: string) =>
      apiRequest<Turn>(`/knowledge-bases/${kbId}/questions`, {
        method: 'POST',
        body: { question, conversation_id: conversationId },
      }),
    onSuccess: (turn) => {
      client.setQueryData<Conversation>(
        keys.detail(turn.conversation_id),
        (known) => known && { ...known, turns: [...known.turns, turn] },
      )
      return client.invalidateQueries({ queryKey: keys.lists })
    },
  })
}

export function useDeleteConversation(id: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => apiRequest<void>(`/conversations/${id}`, { method: 'DELETE' }),
    onSuccess: () => {
      client.removeQueries({ queryKey: keys.detail(id) })
      return client.invalidateQueries({ queryKey: keys.lists })
    },
  })
}
