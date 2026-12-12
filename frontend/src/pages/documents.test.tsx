import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import type { KnowledgeDocument } from '../api/documents'
import { failure, fakeApi, user } from '../test/fakeApi'
import { renderApp } from '../test/renderApp'

const DOCUMENTS = '/knowledge-bases/k1/documents'

function makeDocument(change: Partial<KnowledgeDocument> = {}): KnowledgeDocument {
  return {
    id: 'd1',
    knowledge_base_id: 'k1',
    filename: 'policy.pdf',
    file_type: 'pdf',
    size_bytes: 2048,
    status: 'ready',
    failure: null,
    page_count: 2,
    passage_count: 1,
    created_at: '2026-12-01T10:00:00Z',
    processed_at: '2026-12-01T10:00:05Z',
    ...change,
  }
}

const base = {
  'GET /auth/me': () => ({ status: 200, body: user }),
  'GET /knowledge-bases/k1': () => ({
    status: 200,
    body: {
      id: 'k1',
      name: 'Policies',
      description: '',
      created_at: '2026-12-01T10:00:00Z',
      updated_at: '2026-12-01T10:00:00Z',
    },
  }),
}

test('uploads several files and explains the one that was refused', async () => {
  let items: KnowledgeDocument[] = []
  const calls = fakeApi({
    ...base,
    [`GET ${DOCUMENTS}`]: () => ({ status: 200, body: items }),
    [`POST ${DOCUMENTS}`]: ({ file = '' }) => {
      if (file === 'copy.txt') {
        return failure(409, 'duplicate_document', 'This file is already in this knowledge base.')
      }
      const created = makeDocument({ id: file, filename: file })
      items = [...items, created]
      return { status: 201, body: created }
    },
  })
  renderApp('/knowledge-bases/k1')
  expect(await screen.findByText('No documents yet')).toBeInTheDocument()

  const files = ['a.txt', 'copy.txt', 'b.txt'].map((name) => new File(['text'], name))
  await userEvent.upload(screen.getByLabelText('Choose documents'), files)
  expect(await screen.findByRole('alert')).toHaveTextContent('copy.txt: This file is already')
  expect(await screen.findByText('2 documents')).toBeInTheDocument()
  expect(calls.filter((call) => call === `POST ${DOCUMENTS}`)).toHaveLength(3)
})

test('an unsupported file is stopped before it is sent', async () => {
  const calls = fakeApi({ ...base, [`GET ${DOCUMENTS}`]: () => ({ status: 200, body: [] }) })
  renderApp('/knowledge-bases/k1')
  const input = await screen.findByLabelText('Choose documents')
  await userEvent.setup({ applyAccept: false }).upload(input, new File(['x'], 'photo.png'))
  expect(await screen.findByRole('alert')).toHaveTextContent('photo.png: Only PDF, DOCX and TXT')
  expect(calls).not.toContain(`POST ${DOCUMENTS}`)
})

test('status updates by itself while a document is processed', async () => {
  let checks = 0
  fakeApi({
    ...base,
    [`GET ${DOCUMENTS}`]: () => ({
      status: 200,
      body: [
        checks++ === 0
          ? makeDocument({ status: 'processing', page_count: null, passage_count: null })
          : makeDocument({ passage_count: 3 }),
      ],
    }),
  })
  renderApp('/knowledge-bases/k1')
  expect(await screen.findByText('Reading the text…')).toBeInTheDocument()
  expect(await screen.findByText('Text ready, 3 passages')).toBeInTheDocument()
})

test('a failed document says why and can be tried again', async () => {
  let item = makeDocument({
    status: 'failed',
    failure: { code: 'no_text', message: 'No text was found.' },
  })
  fakeApi({
    ...base,
    [`GET ${DOCUMENTS}`]: () => ({ status: 200, body: [item] }),
    'POST /documents/d1/retry': () => {
      item = makeDocument()
      return { status: 200, body: item }
    },
  })
  renderApp('/knowledge-bases/k1')
  expect(await screen.findByText(/No text was found/)).toBeInTheDocument()
  await userEvent.click(screen.getByRole('button', { name: 'Try policy.pdf again' }))
  expect(await screen.findByText('Text ready, 1 passage')).toBeInTheDocument()
})

test('deletes a document after confirmation', async () => {
  let items = [makeDocument()]
  fakeApi({
    ...base,
    [`GET ${DOCUMENTS}`]: () => ({ status: 200, body: items }),
    'DELETE /documents/d1': () => {
      items = []
      return { status: 204 }
    },
  })
  renderApp('/knowledge-bases/k1')
  await userEvent.click(await screen.findByRole('button', { name: 'Delete policy.pdf' }))
  const dialog = screen.getByRole('dialog', { name: 'Delete “policy.pdf”?' })
  await userEvent.click(within(dialog).getByRole('button', { name: 'Delete document' }))
  expect(await screen.findByText('No documents yet')).toBeInTheDocument()
})

test('document page shows passages with their pages, one screen at a time', async () => {
  const passage = (position: number) => ({
    position,
    page_start: 1,
    page_end: position === 0 ? 2 : 1,
    heading: null,
    token_count: 12,
    text: `Passage text ${position}`,
  })
  fakeApi({
    ...base,
    'GET /documents/d1': () => ({ status: 200, body: makeDocument({ passage_count: 21 }) }),
    'GET /documents/d1/passages?offset=0&limit=20': () => ({
      status: 200,
      body: { total: 21, items: Array.from({ length: 20 }, (_, index) => passage(index)) },
    }),
    'GET /documents/d1/passages?offset=20&limit=20': () => ({
      status: 200,
      body: { total: 21, items: [passage(20)] },
    }),
  })
  window.scrollTo = () => {}
  renderApp('/documents/d1')
  expect(await screen.findByText('Passage text 0')).toBeInTheDocument()
  expect(screen.getByText('Pages 1–2')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Download original' })).toHaveAttribute(
    'href',
    '/api/documents/d1/file',
  )
  await userEvent.click(screen.getByRole('button', { name: 'Next' }))
  expect(await screen.findByText('Passage text 20')).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()
})

test.each(['/documents/d1', '/knowledge-bases/k1'])('%s can be missing', async (path) => {
  const missing = () => failure(404, 'not_found', 'This does not exist.')
  fakeApi({
    ...base,
    [`GET ${path}`]: missing,
    [`GET ${DOCUMENTS}`]: missing,
  })
  renderApp(path)
  await waitFor(() =>
    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument(),
  )
})
