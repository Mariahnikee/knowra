import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest } from './client'

export interface KnowledgeBase {
  id: string
  name: string
  description: string
  created_at: string
  updated_at: string
}

export interface KnowledgeBaseInput {
  name: string
  description: string
}

const KNOWLEDGE_BASES = ['knowledge-bases'] as const

export function useKnowledgeBases() {
  return useQuery({
    queryKey: KNOWLEDGE_BASES,
    queryFn: ({ signal }) => apiRequest<KnowledgeBase[]>('/knowledge-bases', { signal }),
  })
}

export function useKnowledgeBase(id: string) {
  return useQuery({
    queryKey: [...KNOWLEDGE_BASES, id],
    queryFn: ({ signal }) => apiRequest<KnowledgeBase>(`/knowledge-bases/${id}`, { signal }),
  })
}

/** Create a knowledge base, or change an existing one when given its ID. */
export function useSaveKnowledgeBase(id?: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: KnowledgeBaseInput) =>
      id
        ? apiRequest<KnowledgeBase>(`/knowledge-bases/${id}`, { method: 'PATCH', body })
        : apiRequest<KnowledgeBase>('/knowledge-bases', { method: 'POST', body }),
    onSuccess: () => client.invalidateQueries({ queryKey: KNOWLEDGE_BASES }),
  })
}

export function useDeleteKnowledgeBase(id: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => apiRequest<void>(`/knowledge-bases/${id}`, { method: 'DELETE' }),
    onSuccess: () => client.invalidateQueries({ queryKey: KNOWLEDGE_BASES }),
  })
}
