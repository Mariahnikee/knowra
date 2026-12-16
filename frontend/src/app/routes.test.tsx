import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import { failure, fakeApi } from '../test/fakeApi'
import { renderApp } from '../test/renderApp'

test('home page shows live status and account links', async () => {
  fakeApi({})
  renderApp('/')
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Answers you can trace')
  expect(await screen.findByText(/vector search are running/)).toBeInTheDocument()
  expect(await screen.findByRole('link', { name: 'Create account' })).toBeInTheDocument()
})

test('a failed status check can be retried', async () => {
  let checks = 0
  fakeApi({
    'GET /health/ready': () =>
      checks++ === 0
        ? failure(503, 'service_unavailable', 'The database is not ready.')
        : { status: 200, body: { status: 'ready' } },
  })
  renderApp('/')
  expect(await screen.findByText(/The database is not ready/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Check again' }))
  expect(await screen.findByText(/vector search are running/)).toBeInTheDocument()
})

test('a sleeping server is waited for, then the page carries on', async () => {
  let checks = 0
  fakeApi({
    'GET /health/ready': () =>
      checks++ === 0
        ? { status: 504, body: '<html>Gateway timeout</html>' }
        : { status: 200, body: { status: 'ready' } },
  })
  renderApp('/')
  expect(await screen.findByText('Starting the server…')).toBeInTheDocument()
  expect(
    await screen.findByText(/vector search are running/, {}, { timeout: 10_000 }),
  ).toBeInTheDocument()
  expect(screen.queryByText('Starting the server…')).not.toBeInTheDocument()
  expect(screen.queryByText(/Service unavailable/)).not.toBeInTheDocument()
})

test('unknown addresses show a way back', async () => {
  fakeApi({})
  renderApp('/nope')
  expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  await userEvent.click(screen.getByRole('link', { name: 'Go to the home page' }))
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Answers you can trace')
})
