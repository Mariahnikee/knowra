import { MutationCache, QueryCache, QueryClient } from '@tanstack/react-query'
import { setCurrentUser } from '../api/auth'
import { ApiError, isServerStarting, STARTING_RETRIES, STARTING_RETRY_MS } from '../api/client'

export function createQueryClient() {
  // A session can end while a page is open. Clearing the user sends them to the login page.
  const onError = (error: unknown) => {
    if (error instanceof ApiError && error.code === 'not_authenticated') {
      void setCurrentUser(client, null)
    }
  }

  const client: QueryClient = new QueryClient({
    queryCache: new QueryCache({ onError }),
    mutationCache: new MutationCache({ onError }),
    defaultOptions: {
      queries: {
        staleTime: 30_000,
        // A 4xx will fail the same way again, so only retry faults that may pass. A server that is
        // starting is waited for, since it will answer within a minute.
        retry: (failures, error) =>
          isServerStarting(error)
            ? failures < STARTING_RETRIES
            : failures < 2 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
        retryDelay: (attempt, error) =>
          isServerStarting(error) ? STARTING_RETRY_MS : Math.min(1000 * 2 ** attempt, 30_000),
      },
    },
  })
  return client
}
