import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef } from 'react'
import { useReadiness } from '../api/health'

/**
 * Explains the wait while a sleeping server starts. Once it answers, requests that failed while it
 * was starting are made again.
 */
export function WakeNotice() {
  const { isPending, isSuccess, failureCount } = useReadiness()
  const queryClient = useQueryClient()
  const waited = useRef(false)
  const starting = isPending && failureCount > 0

  useEffect(() => {
    if (starting) {
      waited.current = true
    } else if (isSuccess && waited.current) {
      waited.current = false
      void queryClient.refetchQueries({ predicate: (query) => query.state.status === 'error' })
    }
  }, [starting, isSuccess, queryClient])

  if (!starting) return null
  return (
    <div role="status" className="mt-6 border-l-4 border-link bg-sheet px-4 py-3 text-sm">
      <p className="font-semibold">Starting the server…</p>
      <p className="mt-1 text-muted">
        Knowra runs on a free plan that sleeps when nobody is using it. The first visit can take up
        to a minute. This page will carry on by itself.
      </p>
    </div>
  )
}
