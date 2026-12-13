import { useRef, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import { useChangePassword, useDeleteAccount, useUpdateProfile } from '../api/account'
import { useCurrentUser, type User } from '../api/auth'
import { ApiError } from '../api/client'
import { useOverview } from '../api/overview'
import { Button } from '../components/Button'
import { Dialog } from '../components/Dialog'
import { Field } from '../components/Field'
import { FormError } from '../components/FormError'
import { LoadError } from '../components/LoadError'

const rejects = (error: Error | null, field: string) =>
  error instanceof ApiError && error.fields.includes(field)
const isWrongPassword = (error: Error | null) =>
  error instanceof ApiError && error.code === 'wrong_password'

export function SettingsPage() {
  const { data: user } = useCurrentUser()
  if (!user) return null
  return (
    <section className="py-10 sm:py-14">
      <title>Settings | Knowra</title>
      <h1 className="text-4xl font-bold tracking-tight">Settings</h1>
      <div className="mt-8 divide-y divide-line border border-line bg-sheet">
        <Profile user={user} />
        <Password email={user.email} />
        <Usage />
        <DeleteAccount />
      </div>
    </section>
  )
}

function Section({ title, about, children }: { title: string; about: string; children: ReactNode }) {
  return (
    <section className="grid gap-x-12 gap-y-5 px-5 py-8 sm:px-8 lg:grid-cols-[18rem_minmax(0,30rem)]">
      <div>
        <h2 className="text-xl font-bold">{title}</h2>
        <p className="mt-1 text-muted">{about}</p>
      </div>
      <div>{children}</div>
    </section>
  )
}

function Saved({ children }: { children: string | false }) {
  return (
    <p role="status" className="text-ok empty:hidden">
      {children}
    </p>
  )
}

function Profile({ user }: { user: User }) {
  const update = useUpdateProfile()
  const badName = rejects(update.error, 'name')
  return (
    <Section title="Profile" about={`You log in with ${user.email}.`}>
      <form
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault()
          const name = new FormData(event.currentTarget).get('name')
          update.mutate({ name: typeof name === 'string' ? name : '' })
        }}
      >
        {!badName && <FormError error={update.error} />}
        <Field
          label="Name"
          name="name"
          autoComplete="name"
          required
          maxLength={100}
          defaultValue={user.name}
          onChange={() => update.reset()}
          error={badName && 'Enter your name.'}
        />
        <div className="flex flex-wrap items-center gap-4">
          <Button type="submit" disabled={update.isPending}>
            {update.isPending ? 'Saving…' : 'Save name'}
          </Button>
          <Saved>{update.isSuccess && 'Name saved.'}</Saved>
        </div>
      </form>
    </Section>
  )
}

function Password({ email }: { email: string }) {
  const change = useChangePassword()
  const form = useRef<HTMLFormElement>(null)
  const wrong = isWrongPassword(change.error)
  const badNew = rejects(change.error, 'new_password')
  return (
    <Section title="Password" about="Changing it logs you out on every other device.">
      <form
        ref={form}
        className="space-y-5"
        onSubmit={(event) => {
          event.preventDefault()
          const data = new FormData(event.currentTarget)
          change.mutate(
            {
              current_password: String(data.get('current') ?? ''),
              new_password: String(data.get('new') ?? ''),
            },
            { onSuccess: () => form.current?.reset() },
          )
        }}
      >
        {!wrong && !badNew && <FormError error={change.error} />}
        {/* Tells password managers which account this is. */}
        <input type="text" name="username" autoComplete="username" value={email} readOnly hidden />
        <Field
          label="Current password"
          name="current"
          type="password"
          autoComplete="current-password"
          required
          maxLength={128}
          error={wrong && 'This password is incorrect.'}
        />
        <Field
          label="New password"
          name="new"
          type="password"
          autoComplete="new-password"
          required
          minLength={12}
          maxLength={128}
          hint="At least 12 characters. A few unrelated words work well."
          error={badNew && 'Use between 12 and 128 characters.'}
        />
        <div className="flex flex-wrap items-center gap-4">
          <Button type="submit" disabled={change.isPending}>
            {change.isPending ? 'Changing…' : 'Change password'}
          </Button>
          <Saved>{change.isSuccess && 'Password changed.'}</Saved>
        </div>
      </form>
    </Section>
  )
}

function Usage() {
  const { data, error, refetch, isFetching } = useOverview()
  return (
    <Section
      title="Usage"
      about="Your own limits. The AI service also has a daily limit that all users share."
    >
      {error && !data && (
        <LoadError error={error} onRetry={() => void refetch()} retrying={isFetching} />
      )}
      {!error && !data && <p className="text-muted">Loading usage…</p>}
      {data && (
        <dl className="space-y-5">
          <Meter
            label="Questions in the last 24 hours"
            used={data.questions_last_day}
            limit={data.limits.questions_per_day}
          />
          <Meter label="Documents" used={data.documents.total} limit={data.limits.documents} />
          <Meter
            label="Knowledge bases"
            used={data.knowledge_bases}
            limit={data.limits.knowledge_bases}
          />
        </dl>
      )}
    </Section>
  )
}

function Meter({ label, used, limit }: { label: string; used: number; limit: number }) {
  return (
    <div>
      <div className="flex justify-between gap-4">
        <dt className="font-semibold">{label}</dt>
        <dd className="text-muted tabular-nums">
          {used.toLocaleString()} of {limit.toLocaleString()}
        </dd>
      </div>
      <div aria-hidden className="mt-2 h-1.5 bg-desk">
        <div className="h-full bg-link" style={{ width: `${Math.min(100, (used / limit) * 100)}%` }} />
      </div>
    </div>
  )
}

function DeleteAccount() {
  const [open, setOpen] = useState(false)
  return (
    <Section title="Delete account" about="Removes everything you have stored in Knowra.">
      <Button variant="secondary" onClick={() => setOpen(true)}>
        Delete account…
      </Button>
      {open && <DeleteAccountDialog onClose={() => setOpen(false)} />}
    </Section>
  )
}

function DeleteAccountDialog({ onClose }: { onClose: () => void }) {
  const navigate = useNavigate()
  // Leaves at once. Otherwise this page would still be shown when the user is cleared, and would
  // redirect to the login page.
  const remove = useDeleteAccount(() => navigate('/', { flushSync: true }))
  const wrong = isWrongPassword(remove.error)
  return (
    <Dialog title="Delete your account?" onClose={onClose}>
      <p className="mt-3 text-muted">
        Your knowledge bases, documents, questions and answers are deleted with it. This can’t be
        undone.
      </p>
      <form
        className="mt-6 space-y-5"
        onSubmit={(event) => {
          event.preventDefault()
          remove.mutate(String(new FormData(event.currentTarget).get('password') ?? ''))
        }}
      >
        {!wrong && <FormError error={remove.error} />}
        <Field
          label="Enter your password to confirm"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          maxLength={128}
          error={wrong && 'This password is incorrect.'}
        />
        <div className="flex flex-wrap justify-end gap-3">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" variant="danger" disabled={remove.isPending}>
            {remove.isPending ? 'Deleting…' : 'Delete account'}
          </Button>
        </div>
      </form>
    </Dialog>
  )
}
