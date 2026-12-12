import { QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { expect, test, vi } from 'vitest'
import { createQueryClient } from './queryClient'
import { routes } from './routes'

const ready = () => Response.json({ status: 'ready', database: 'ok', vector_search: 'ok' })
const unavailable = () =>
  Response.json(
    {
      error: {
        code: 'service_unavailable',
        message: 'The database is not ready.',
        request_id: 'abc',
      },
    },
    { status: 503 },
  )

function renderAt(path: string) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />
    </QueryClientProvider>,
  )
}

test('home page shows live status from the API', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(ready()))
  renderAt('/')
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Answers you can trace')
  expect(await screen.findByText(/vector search are running/)).toBeInTheDocument()
})

test('a failed status check can be retried', async () => {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValueOnce(unavailable()).mockResolvedValueOnce(ready()),
  )
  renderAt('/')
  expect(await screen.findByText(/The database is not ready/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Check again' }))
  expect(await screen.findByText(/vector search are running/)).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Check again' })).not.toBeInTheDocument()
})

test('unknown addresses show a way back', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(ready()))
  renderAt('/nope')
  expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument()
  await userEvent.click(screen.getByRole('link', { name: 'Go to the home page' }))
  expect(screen.getByRole('heading', { level: 1 })).toHaveTextContent('Answers you can trace')
})
