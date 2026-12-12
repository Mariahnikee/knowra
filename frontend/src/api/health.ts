import { useQuery } from '@tanstack/react-query'
import { apiRequest } from './client'

export interface Readiness {
  status: 'ready'
  database: 'ok'
  vector_search: 'ok'
}

export function useReadiness() {
  return useQuery({
    queryKey: ['health', 'ready'],
    queryFn: ({ signal }) => apiRequest<Readiness>('/health/ready', { signal }),
    retry: false,
  })
}
