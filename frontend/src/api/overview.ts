import { useQuery } from '@tanstack/react-query'
import { apiRequest } from './client'
import type { ConversationSummary } from './conversations'
import { POLL_MS, type KnowledgeDocument } from './documents'

export interface Overview {
  knowledge_bases: number
  documents: Record<'total' | KnowledgeDocument['status'], number>
  questions: number
  questions_last_day: number
  limits: { knowledge_bases: number; documents: number; questions_per_day: number }
  recent_documents: KnowledgeDocument[]
  recent_conversations: ConversationSummary[]
}

export function useOverview() {
  return useQuery({
    queryKey: ['overview'],
    queryFn: ({ signal }) => apiRequest<Overview>('/overview', { signal }),
    // Other pages change these numbers, so check again on every visit.
    staleTime: 0,
    refetchInterval: ({ state }) => {
      const documents = state.data?.documents
      return documents && documents.queued + documents.processing > 0 ? POLL_MS : false
    },
  })
}
