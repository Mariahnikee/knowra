import { Link, Outlet } from 'react-router'
import { AccountNav } from './AccountNav'
import { SystemStatus } from './SystemStatus'
import { WakeNotice } from './WakeNotice'

export function SiteLayout() {
  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:bg-sheet focus:px-4 focus:py-2"
      >
        Skip to content
      </a>
      <header className="border-b border-line bg-sheet">
        <div className="mx-auto flex min-h-17 max-w-6xl flex-wrap items-center justify-between gap-x-6 px-5 py-2">
          <Link
            to="/"
            className="inline-flex min-h-11 items-center gap-2.5 text-xl font-bold tracking-tight"
          >
            <img src="/favicon.svg" alt="" className="size-7" />
            Knowra
          </Link>
          <AccountNav />
        </div>
      </header>
      <main id="main" tabIndex={-1} className="mx-auto w-full max-w-6xl flex-1 px-5 outline-none">
        <WakeNotice />
        <Outlet />
      </main>
      <footer className="border-t border-line bg-sheet">
        <div className="mx-auto max-w-6xl px-5 py-4">
          <SystemStatus />
        </div>
      </footer>
    </div>
  )
}
