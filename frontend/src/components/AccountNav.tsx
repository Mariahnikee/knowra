import { Link, NavLink } from 'react-router'
import { useCurrentUser, useLogOut } from '../api/auth'
import { Button, buttonClass } from './Button'

export function AccountNav() {
  const { data: user } = useCurrentUser()
  const logOut = useLogOut()

  if (user === undefined) return null
  if (user === null) {
    return (
      <nav aria-label="Account" className="-ml-2 flex items-center gap-2 sm:ml-0">
        <Link to="/login" className={buttonClass('text')}>
          Log in
        </Link>
        <Link to="/signup" className={buttonClass('primary')}>
          Create account
        </Link>
      </nav>
    )
  }
  return (
    <nav aria-label="Account" className="flex flex-wrap items-center gap-x-4 gap-y-1">
      <NavLink
        to="/knowledge-bases"
        className="inline-flex min-h-11 items-center font-semibold aria-[current=page]:underline aria-[current=page]:decoration-2 aria-[current=page]:underline-offset-8"
      >
        Knowledge bases
      </NavLink>
      <span className="hidden max-w-48 truncate text-muted sm:inline">{user.name}</span>
      <Button variant="text" onClick={() => logOut.mutate()} disabled={logOut.isPending}>
        {logOut.isPending ? 'Logging out…' : 'Log out'}
      </Button>
      {logOut.error && (
        <span role="alert" className="text-sm text-danger">
          You are still logged in. {logOut.error.message}
        </span>
      )}
    </nav>
  )
}
