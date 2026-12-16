import { useQuery } from '@tanstack/react-query'
import { apiRequest, isServerStarting, STARTING_RETRIES, STARTING_RETRY_MS } from './client'

export interface Readiness {
  status: 'ready'
  database: 'ok'
  vector_search: 'ok'
}

export function useReadiness() {
  return useQuery({
    queryKey: ['health', 'ready'],
    queryFn: ({ signal }) => apiRequest<Readiness>('/health/ready', { signal }),
    retry: (failures, error) => isServerStarting(error) && failures < STARTING_RETRIES,
    retryDelay: STARTING_RETRY_MS,
  })
}
