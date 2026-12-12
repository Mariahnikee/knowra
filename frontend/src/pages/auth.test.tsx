import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import { failure, fakeApi, notAuthenticated, user } from '../test/fakeApi'
import { renderApp } from '../test/renderApp'

async function fillLogIn(password = 'correct horse battery') {
  await userEvent.type(await screen.findByLabelText('Email'), 'ada@example.com')
  await userEvent.type(screen.getByLabelText('Password'), password)
  await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
}

test('a visitor is sent to log in, then back to the page they wanted', async () => {
  fakeApi({
    'POST /auth/login': () => ({ status: 200, body: user }),
    'GET /knowledge-bases': () => ({ status: 200, body: [] }),
  })
  const router = renderApp('/knowledge-bases')
  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
  await fillLogIn()
  expect(await screen.findByText('You have no knowledge bases yet')).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/knowledge-bases')
})

test('a wrong password is explained and the email is kept', async () => {
  fakeApi({
    'POST /auth/login': () =>
      failure(401, 'invalid_credentials', 'The email or password is incorrect.'),
  })
  renderApp('/login')
  await fillLogIn('nope')
  expect(await screen.findByRole('alert')).toHaveTextContent('The email or password is incorrect.')
  expect(screen.getByLabelText('Email')).toHaveValue('ada@example.com')
})

test('sign-up errors appear beside the field', async () => {
  fakeApi({
    'POST /auth/signup': () => failure(422, 'validation_error', 'Not valid.', ['email']),
  })
  renderApp('/signup')
  await userEvent.type(screen.getByLabelText('Name'), 'Ada')
  await userEvent.type(screen.getByLabelText('Email'), 'ada@localhost')
  await userEvent.type(screen.getByLabelText('Password'), 'correct horse battery')
  await userEvent.click(screen.getByRole('button', { name: 'Create account' }))
  await waitFor(() => expect(screen.getByLabelText('Email')).toBeInvalid())
  expect(screen.getByLabelText('Email')).toHaveAccessibleDescription('Enter a valid email address.')
})

test('logging out leaves the private page', async () => {
  fakeApi({
    'GET /auth/me': () => ({ status: 200, body: user }),
    'GET /knowledge-bases': () => ({ status: 200, body: [] }),
    'POST /auth/logout': () => ({ status: 204 }),
  })
  renderApp('/knowledge-bases')
  await userEvent.click(await screen.findByRole('button', { name: 'Log out' }))
  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
})

test('a session that ends mid-visit returns to the login page', async () => {
  fakeApi({
    'GET /auth/me': () => ({ status: 200, body: user }),
    'GET /knowledge-bases': () => notAuthenticated,
  })
  renderApp('/knowledge-bases')
  expect(await screen.findByRole('heading', { name: 'Log in' })).toBeInTheDocument()
})
