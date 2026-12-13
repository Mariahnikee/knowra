import { useState } from 'react'
import { Link, NavLink } from 'react-router'
import { useCurrentUser, useLogOut } from '../api/auth'
import { Button, buttonClass } from './Button'

const PAGES = [
  ['/dashboard', 'Dashboard'],
  ['/knowledge-bases', 'Knowledge bases'],
  ['/documents', 'Documents'],
  ['/history', 'History'],
  ['/settings', 'Settings'],
] as const

export function AccountNav() {
  const { data: user } = useCurrentUser()
  const logOut = useLogOut()
  const [open, setOpen] = useState(false)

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
    <>
      <Button
        variant="secondary"
        className="lg:hidden"
        aria-expanded={open}
        aria-controls="main-menu"
        onClick={() => setOpen(!open)}
      >
        Menu
      </Button>
      <nav
        id="main-menu"
        aria-label="Main"
        className={`${open ? 'flex' : 'hidden'} w-full flex-col pb-2 lg:flex lg:w-auto lg:flex-row lg:items-center lg:gap-x-6 lg:pb-0`}
      >
        {PAGES.map(([to, label]) => (
          <NavLink
            key={to}
            to={to}
            onClick={() => setOpen(false)}
            className="inline-flex min-h-11 items-center font-semibold hover:text-link aria-[current=page]:underline aria-[current=page]:decoration-2 aria-[current=page]:underline-offset-8"
          >
            {label}
          </NavLink>
        ))}
        <Button
          variant="text"
          className="-ml-2 self-start lg:ml-0"
          onClick={() => logOut.mutate()}
          disabled={logOut.isPending}
        >
          {logOut.isPending ? 'Logging out…' : 'Log out'}
        </Button>
        {logOut.error && (
          <span role="alert" className="text-sm text-danger">
            You are still logged in. {logOut.error.message}
          </span>
        )}
      </nav>
    </>
  )
}
