import { Navigate, Outlet, useLocation } from 'react-router'
import { useCurrentUser } from '../api/auth'
import { LoadError } from './LoadError'

export function RequireAuth() {
  const { data: user, isPending, error, refetch, isFetching } = useCurrentUser()
  const { pathname } = useLocation()

  if (isPending) return <p className="py-16 text-muted">Loading…</p>
  if (error && user === undefined) {
    return <LoadError error={error} onRetry={() => void refetch()} retrying={isFetching} />
  }
  if (!user) return <Navigate to="/login" state={{ from: pathname }} replace />
  return <Outlet />
}
