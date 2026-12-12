import type { FormEvent, ReactNode } from 'react'
import { Link, Navigate, useLocation } from 'react-router'
import { useCurrentUser, useLogIn, useSignUp } from '../api/auth'
import { ApiError } from '../api/client'
import { Button } from '../components/Button'
import { Field } from '../components/Field'
import { FormError } from '../components/FormError'

/** The page the visitor was sent here from, set by RequireAuth. */
function useDestination() {
  const state: unknown = useLocation().state
  if (typeof state === 'object' && state !== null && 'from' in state) {
    if (typeof state.from === 'string') return state.from
  }
  return '/knowledge-bases'
}

function readForm(event: FormEvent<HTMLFormElement>) {
  event.preventDefault()
  const data = new FormData(event.currentTarget)
  return (name: string) => String(data.get(name) ?? '')
}

function rejected(error: Error | null, field: string, message: string) {
  return error instanceof ApiError && error.fields.includes(field) && message
}

function hasFieldErrors(error: Error | null) {
  return error instanceof ApiError && error.fields.length > 0
}

function AuthPage({ title, children }: { title: string; children: ReactNode }) {
  const { data: user } = useCurrentUser()
  const destination = useDestination()
  if (user) return <Navigate to={destination} replace />
  return (
    <section className="mx-auto max-w-md py-12 sm:py-20">
      <title>{`${title} | Knowra`}</title>
      <h1 className="text-4xl font-bold tracking-tight">{title}</h1>
      {children}
    </section>
  )
}

export function LogInPage() {
  const logIn = useLogIn()
  const state: unknown = useLocation().state

  return (
    <AuthPage title="Log in">
      <form
        className="mt-8 space-y-5"
        onSubmit={(event) => {
          const value = readForm(event)
          logIn.mutate({ email: value('email'), password: value('password') })
        }}
      >
        {!hasFieldErrors(logIn.error) && <FormError error={logIn.error} />}
        <Field
          label="Email"
          name="email"
          type="email"
          autoComplete="username"
          required
          maxLength={254}
          error={rejected(logIn.error, 'email', 'Enter a valid email address.')}
        />
        <Field
          label="Password"
          name="password"
          type="password"
          autoComplete="current-password"
          required
          maxLength={128}
        />
        <Button type="submit" className="w-full" disabled={logIn.isPending}>
          {logIn.isPending ? 'Logging in…' : 'Log in'}
        </Button>
      </form>
      <p className="mt-6">
        New to Knowra?{' '}
        <Link to="/signup" state={state} className="font-semibold text-link underline underline-offset-4">
          Create an account
        </Link>
      </p>
    </AuthPage>
  )
}

export function SignUpPage() {
  const signUp = useSignUp()
  const state: unknown = useLocation().state

  return (
    <AuthPage title="Create your account">
      <form
        className="mt-8 space-y-5"
        onSubmit={(event) => {
          const value = readForm(event)
          signUp.mutate({
            name: value('name'),
            email: value('email'),
            password: value('password'),
          })
        }}
      >
        {!hasFieldErrors(signUp.error) && <FormError error={signUp.error} />}
        <Field
          label="Name"
          name="name"
          autoComplete="name"
          required
          maxLength={100}
          error={rejected(signUp.error, 'name', 'Enter your name.')}
        />
        <Field
          label="Email"
          name="email"
          type="email"
          autoComplete="username"
          required
          maxLength={254}
          error={rejected(signUp.error, 'email', 'Enter a valid email address.')}
        />
        <Field
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          required
          minLength={12}
          maxLength={128}
          hint="At least 12 characters. A few unrelated words work well."
          error={rejected(signUp.error, 'password', 'Use between 12 and 128 characters.')}
        />
        <Button type="submit" className="w-full" disabled={signUp.isPending}>
          {signUp.isPending ? 'Creating account…' : 'Create account'}
        </Button>
      </form>
      <p className="mt-6">
        Already have an account?{' '}
        <Link to="/login" state={state} className="font-semibold text-link underline underline-offset-4">
          Log in
        </Link>
      </p>
    </AuthPage>
  )
}
