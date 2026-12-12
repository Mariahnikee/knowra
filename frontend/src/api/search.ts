import { useMutation } from '@tanstack/react-query'
import { apiRequest } from './client'

export interface SearchResult {
  document_id: string
  filename: string
  position: number
  page_start: number | null
  page_end: number | null
  heading: string | null
  text: string
  similarity: number
}

/** A mutation, not a query: each search costs money, so it must never refetch by itself. */
export function useSearch(kbId: string) {
  return useMutation({
    mutationFn: async (query: string) => {
      const { results } = await apiRequest<{ results: SearchResult[] }>(
        `/knowledge-bases/${kbId}/search`,
        { method: 'POST', body: { query } },
      )
      return { query, results }
    },
  })
}
