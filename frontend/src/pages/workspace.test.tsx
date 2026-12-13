import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import type { KnowledgeDocument } from '../api/documents'
import type { Overview } from '../api/overview'
import { failure, fakeApi, notAuthenticated, user } from '../test/fakeApi'
import { renderApp } from '../test/renderApp'

const DATE = '2026-12-01T10:00:00Z'
const ok = (body: unknown) => () => ({ status: 200, body })

const bases = [
  { id: 'k1', name: 'Policies', description: '', created_at: DATE, updated_at: DATE },
  { id: 'k2', name: 'Contracts', description: '', created_at: DATE, updated_at: DATE },
]
const conversation = (id: string, title: string) => ({
  id,
  knowledge_base_id: 'k1',
  title,
  created_at: DATE,
  updated_at: DATE,
})
const makeDocument = (change: Partial<KnowledgeDocument>): KnowledgeDocument => ({
  id: 'd1',
  knowledge_base_id: 'k1',
  filename: 'handbook.pdf',
  file_type: 'pdf',
  size_bytes: 2048,
  status: 'ready',
  failure: null,
  page_count: 3,
  passage_count: 4,
  created_at: DATE,
  processed_at: DATE,
  ...change,
})
const documents = [
  makeDocument({}),
  makeDocument({ id: 'd2', filename: 'lease.docx', knowledge_base_id: 'k2' }),
  makeDocument({
    id: 'd3',
    filename: 'scan.pdf',
    status: 'failed',
    failure: { code: 'no_text', message: 'No text was found.' },
  }),
]
const overview: Overview = {
  knowledge_bases: 2,
  documents: { total: 3, queued: 0, processing: 0, ready: 2, failed: 1 },
  questions: 7,
  questions_last_day: 12,
  limits: { knowledge_bases: 100, documents: 200, questions_per_day: 100 },
  recent_documents: documents.slice(0, 1),
  recent_conversations: [conversation('c1', 'How much leave?')],
}
const signedIn = { 'GET /auth/me': ok(user), 'GET /knowledge-bases': ok(bases) }

test('dashboard links each number to the matching documents', async () => {
  fakeApi({ ...signedIn, 'GET /overview': ok(overview), 'GET /documents': ok(documents) })
  renderApp('/dashboard')
  expect(await screen.findByRole('link', { name: 'Questions in history 7' })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'How much leave?' })).toHaveAttribute(
    'href',
    '/conversations/c1',
  )
  await userEvent.click(screen.getByRole('link', { name: 'Not processed 1' }))
  expect(await screen.findByRole('link', { name: 'scan.pdf' })).toBeInTheDocument()
  expect(screen.queryByRole('link', { name: 'handbook.pdf' })).not.toBeInTheDocument()
})

test('a new account is told where to start', async () => {
  fakeApi({ ...signedIn, 'GET /overview': ok({ ...overview, knowledge_bases: 0 }) })
  renderApp('/dashboard')
  expect(await screen.findByText('Set up your first knowledge base')).toBeInTheDocument()
})

test('documents can be filtered by name, status and knowledge base', async () => {
  fakeApi({ ...signedIn, 'GET /documents': ok(documents) })
  const router = renderApp('/documents')
  expect(await screen.findByRole('heading', { name: '3 documents' })).toBeInTheDocument()

  const bases = screen.getByLabelText('Knowledge base')
  await userEvent.selectOptions(bases, await within(bases).findByText('Contracts'))
  expect(screen.getByRole('heading', { name: '1 of 3 documents' })).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'lease.docx' })).toBeInTheDocument()

  await userEvent.type(screen.getByLabelText('File name'), 'SCAN')
  expect(screen.getByText('No documents match these filters.')).toBeInTheDocument()
  expect(router.state.location.search).toBe('?knowledge-base=k2&name=SCAN')

  await userEvent.click(screen.getByRole('button', { name: 'Clear filters' }))
  expect(screen.getByRole('heading', { name: '3 documents' })).toBeInTheDocument()
  expect(screen.getByLabelText('File name')).toHaveValue('')
})

test('a document can be deleted from the library', async () => {
  let remaining = documents
  fakeApi({
    ...signedIn,
    'GET /documents': () => ({ status: 200, body: remaining }),
    'DELETE /documents/d2': () => {
      remaining = documents.filter(({ id }) => id !== 'd2')
      return { status: 204 }
    },
  })
  renderApp('/documents')
  await userEvent.click(await screen.findByRole('button', { name: 'Delete lease.docx' }))
  await userEvent.click(screen.getByRole('button', { name: 'Delete document' }))
  expect(await screen.findByRole('heading', { name: '2 documents' })).toBeInTheDocument()
  await waitFor(() => expect(screen.getByRole('heading', { level: 1 })).toHaveFocus())
})

test('history can be searched and loads older conversations', async () => {
  const page = Array.from({ length: 30 }, (_, i) => conversation(`c${i}`, `Question ${i}`))
  fakeApi({
    ...signedIn,
    'GET /conversations?limit=30&offset=0': ok(page),
    'GET /conversations?limit=30&offset=30': ok([conversation('c30', 'The oldest question')]),
    'GET /conversations?limit=30&offset=0&containing=pay+%26+leave': ok([]),
  })
  renderApp('/history')
  await userEvent.click(await screen.findByRole('button', { name: 'Show older conversations' }))
  expect(await screen.findByRole('link', { name: 'The oldest question' })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: 'Show older conversations' })).not.toBeInTheDocument()

  await userEvent.type(screen.getByLabelText('Find words in your questions'), 'pay & leave{Enter}')
  expect(await screen.findByText('No question contains “pay & leave”.')).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Show all' }))
  expect(await screen.findByRole('link', { name: 'Question 0' })).toBeInTheDocument()
})

test('settings saves a new name and shows usage', async () => {
  fakeApi({
    ...signedIn,
    'GET /overview': ok(overview),
    'PATCH /account': ({ name }) => ({ status: 200, body: { ...user, name } }),
  })
  renderApp('/settings')
  const name = await screen.findByLabelText('Name')
  await userEvent.clear(name)
  await userEvent.type(name, 'Ada Lovelace')
  await userEvent.click(screen.getByRole('button', { name: 'Save name' }))
  expect(await screen.findByText('Name saved.')).toBeInTheDocument()
  expect(name).toHaveValue('Ada Lovelace')
  expect(await screen.findByText('12 of 100')).toBeInTheDocument()
})

test('a wrong current password is shown beside its field', async () => {
  let attempts = 0
  fakeApi({
    ...signedIn,
    'GET /overview': ok(overview),
    'POST /account/password': () =>
      attempts++ === 0
        ? failure(403, 'wrong_password', 'This password is incorrect.')
        : { status: 204 },
  })
  renderApp('/settings')
  const current = await screen.findByLabelText('Current password')
  await userEvent.type(current, 'wrong')
  await userEvent.type(screen.getByLabelText('New password'), 'seven quiet lanterns')
  await userEvent.click(screen.getByRole('button', { name: 'Change password' }))
  await waitFor(() => expect(current).toHaveAccessibleDescription('This password is incorrect.'))
  await userEvent.click(screen.getByRole('button', { name: 'Change password' }))
  expect(await screen.findByText('Password changed.')).toBeInTheDocument()
  expect(current).toHaveValue('')
})

test('deleting the account needs the password and leads to the home page', async () => {
  let deletedWith = ''
  fakeApi({
    ...signedIn,
    'GET /auth/me': () => (deletedWith ? notAuthenticated : { status: 200, body: user }),
    'GET /overview': ok(overview),
    'POST /account/delete': ({ password = '' }) => {
      deletedWith = password
      return { status: 204 }
    },
  })
  const router = renderApp('/settings')
  await userEvent.click(await screen.findByRole('button', { name: 'Delete account…' }))
  await userEvent.type(screen.getByLabelText('Enter your password to confirm'), 'my password')
  await userEvent.click(screen.getByRole('button', { name: 'Delete account' }))
  expect(await screen.findByRole('link', { name: 'Create account' })).toBeInTheDocument()
  expect(deletedWith).toBe('my password')
  expect(router.state.location.pathname).toBe('/')
})
