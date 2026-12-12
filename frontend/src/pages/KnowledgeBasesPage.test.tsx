import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import type { KnowledgeBase } from '../api/knowledgeBases'
import { failure, fakeApi, user } from '../test/fakeApi'
import { renderApp } from '../test/renderApp'

const contracts: KnowledgeBase = {
  id: 'k1',
  name: 'Contracts',
  description: 'Supplier agreements',
  created_at: '2026-12-01T10:00:00Z',
  updated_at: '2026-12-01T10:00:00Z',
}

function setUp(initial: KnowledgeBase[]) {
  let items = initial
  const calls = fakeApi({
    'GET /auth/me': () => ({ status: 200, body: user }),
    'GET /knowledge-bases': () => ({ status: 200, body: items }),
    'POST /knowledge-bases': ({ name = '', description = '' }) => {
      if (items.some((item) => item.name === name)) {
        return failure(409, 'name_taken', 'You already have a knowledge base with this name.')
      }
      const created = { ...contracts, id: 'k2', name, description }
      items = [...items, created]
      return { status: 201, body: created }
    },
    'PATCH /knowledge-bases/k1': (change) => {
      items = items.map((item) => (item.id === 'k1' ? { ...item, ...change } : item))
      return { status: 200, body: items[0] }
    },
    'DELETE /knowledge-bases/k1': () => {
      items = items.filter((item) => item.id !== 'k1')
      return { status: 204 }
    },
  })
  renderApp('/knowledge-bases')
  return calls
}

test('creates a knowledge base', async () => {
  setUp([])
  await screen.findByText('You have no knowledge bases yet')
  await userEvent.click(screen.getByRole('button', { name: 'New knowledge base' }))
  const dialog = screen.getByRole('dialog', { name: 'New knowledge base' })
  await userEvent.type(within(dialog).getByLabelText('Name'), 'Policies')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Create knowledge base' }))
  expect(await screen.findByRole('heading', { name: 'Policies' })).toBeInTheDocument()
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
})

test('a duplicate name is explained and nothing typed is lost', async () => {
  setUp([contracts])
  await userEvent.click(await screen.findByRole('button', { name: 'New knowledge base' }))
  await userEvent.type(screen.getByLabelText('Name'), 'Contracts')
  await userEvent.click(screen.getByRole('button', { name: 'Create knowledge base' }))
  await waitFor(() =>
    expect(screen.getByLabelText('Name')).toHaveAccessibleDescription(/already have/),
  )
  expect(screen.getByLabelText('Name')).toHaveValue('Contracts')
})

test('edits a knowledge base', async () => {
  setUp([contracts])
  await userEvent.click(await screen.findByRole('button', { name: 'Edit Contracts' }))
  const name = screen.getByLabelText('Name')
  expect(name).toHaveValue('Contracts')
  await userEvent.clear(name)
  await userEvent.type(name, 'Agreements')
  await userEvent.click(screen.getByRole('button', { name: 'Save changes' }))
  expect(await screen.findByRole('heading', { name: 'Agreements' })).toBeInTheDocument()
  expect(screen.getByText('Supplier agreements')).toBeInTheDocument()
})

test('deletes only after confirmation', async () => {
  const calls = setUp([contracts])
  await userEvent.click(await screen.findByRole('button', { name: 'Delete Contracts' }))
  await userEvent.click(screen.getByRole('button', { name: 'Cancel' }))
  expect(calls).not.toContain('DELETE /knowledge-bases/k1')

  await userEvent.click(screen.getByRole('button', { name: 'Delete Contracts' }))
  await userEvent.click(screen.getByRole('button', { name: 'Delete knowledge base' }))
  expect(await screen.findByText('You have no knowledge bases yet')).toBeInTheDocument()
  expect(calls).toContain('DELETE /knowledge-bases/k1')
})
