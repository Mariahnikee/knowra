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

export function useKnowledgeBases<T = KnowledgeBase[]>(select?: (items: KnowledgeBase[]) => T) {
  return useQuery({
    select,
    queryKey: KNOWLEDGE_BASES,
    queryFn: ({ signal }) => apiRequest<KnowledgeBase[]>('/knowledge-bases', { signal }),
  })
}

const namesById = (items: KnowledgeBase[]) => new Map(items.map(({ id, name }) => [id, name]))

/** Names by ID, or undefined until they have loaded. */
export function useKnowledgeBaseNames() {
  return useKnowledgeBases(namesById).data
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
    onSuccess: () => {
      // Its documents and conversations are deleted with it.
      client.removeQueries({ queryKey: ['documents'] })
      client.removeQueries({ queryKey: ['conversations'] })
      return client.invalidateQueries({ queryKey: KNOWLEDGE_BASES })
    },
  })
}
