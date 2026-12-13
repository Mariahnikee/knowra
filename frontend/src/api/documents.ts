import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { apiRequest } from './client'

export interface KnowledgeDocument {
  id: string
  knowledge_base_id: string
  filename: string
  file_type: 'pdf' | 'docx' | 'txt'
  size_bytes: number
  status: 'queued' | 'processing' | 'ready' | 'failed'
  failure: { code: string; message: string } | null
  page_count: number | null
  passage_count: number | null
  created_at: string
  processed_at: string | null
}

export interface Passage {
  position: number
  page_start: number | null
  page_end: number | null
  heading: string | null
  token_count: number
  text: string
}

export const POLL_MS = 2000

export const isInProgress = ({ status }: KnowledgeDocument) =>
  status === 'queued' || status === 'processing'

const keys = {
  all: ['documents'] as const,
  everywhere: ['documents', 'list'] as const,
  list: (kbId: string) => ['documents', 'list', kbId] as const,
  detail: (id: string) => ['documents', 'detail', id] as const,
  passages: (id: string, offset: number) => ['documents', 'passages', id, offset] as const,
}

export function useDocuments(kbId: string) {
  return useQuery({
    queryKey: keys.list(kbId),
    queryFn: ({ signal }) =>
      apiRequest<KnowledgeDocument[]>(`/knowledge-bases/${kbId}/documents`, { signal }),
    refetchInterval: ({ state }) => (state.data?.some(isInProgress) ? POLL_MS : false),
  })
}

/** Documents from every knowledge base. */
export function useAllDocuments() {
  return useQuery({
    queryKey: keys.everywhere,
    queryFn: ({ signal }) => apiRequest<KnowledgeDocument[]>('/documents', { signal }),
    refetchInterval: ({ state }) => (state.data?.some(isInProgress) ? POLL_MS : false),
  })
}

export function useDocument(id: string) {
  return useQuery({
    queryKey: keys.detail(id),
    queryFn: ({ signal }) => apiRequest<KnowledgeDocument>(`/documents/${id}`, { signal }),
    refetchInterval: ({ state }) => (state.data && isInProgress(state.data) ? POLL_MS : false),
  })
}

export const PASSAGES_PER_PAGE = 20

export function usePassages(id: string, offset: number) {
  return useQuery({
    queryKey: keys.passages(id, offset),
    queryFn: ({ signal }) =>
      apiRequest<{ total: number; items: Passage[] }>(
        `/documents/${id}/passages?offset=${offset}&limit=${PASSAGES_PER_PAGE}`,
        { signal },
      ),
  })
}

export function useUploadDocument(kbId: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (file: File) => {
      const form = new FormData()
      form.append('file', file)
      return apiRequest<KnowledgeDocument>(`/knowledge-bases/${kbId}/documents`, {
        method: 'POST',
        form,
      })
    },
    onSuccess: () => client.invalidateQueries({ queryKey: keys.everywhere }),
  })
}

export function useRetryDocument(id: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => apiRequest<KnowledgeDocument>(`/documents/${id}/retry`, { method: 'POST' }),
    onSettled: () => client.invalidateQueries({ queryKey: keys.all }),
  })
}

export function useDeleteDocument(document: KnowledgeDocument) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => apiRequest<void>(`/documents/${document.id}`, { method: 'DELETE' }),
    onSuccess: () => {
      client.removeQueries({ queryKey: keys.detail(document.id) })
      // Its quotes are gone from saved answers too.
      void client.invalidateQueries({ queryKey: ['conversations'] })
      return client.invalidateQueries({ queryKey: keys.everywhere })
    },
  })
}
