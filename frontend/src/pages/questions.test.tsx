import { screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { expect, test } from 'vitest'
import type { Turn } from '../api/conversations'
import { failure, fakeApi, user } from '../test/fakeApi'
import { renderApp } from '../test/renderApp'

const DATE = '2026-12-01T10:00:00Z'
const LIST = 'GET /conversations?knowledge_base_id=k1'
const ASK = 'POST /knowledge-bases/k1/questions'
const QUOTE = '24 days of paid annual leave'

function makeTurn(change: Partial<Turn> = {}): Turn {
  return {
    id: 't1',
    conversation_id: 'c1',
    question: 'How much leave?',
    claims: [
      {
        text: 'Full-time staff get 24 days.',
        citations: [
          {
            document_id: 'd1',
            filename: 'handbook.pdf',
            quote: QUOTE,
            passage_position: 2,
            page: 7,
            heading: null,
          },
        ],
      },
    ],
    complete: true,
    created_at: DATE,
    ...change,
  }
}

const summary = {
  id: 'c1',
  knowledge_base_id: 'k1',
  title: 'How much leave?',
  created_at: DATE,
  updated_at: DATE,
}
const document = {
  id: 'd1',
  knowledge_base_id: 'k1',
  filename: 'handbook.pdf',
  file_type: 'pdf',
  size_bytes: 2048,
  status: 'ready',
  failure: null,
  page_count: 9,
  passage_count: 3,
  created_at: DATE,
  processed_at: DATE,
}

/** The API for one knowledge base, with a conversation made of the given turns. */
const api = (turns: Turn[]) => ({
  'GET /auth/me': () => ({ status: 200, body: user }),
  'GET /knowledge-bases/k1': () => ({
    status: 200,
    body: { id: 'k1', name: 'Policies', description: '', created_at: DATE, updated_at: DATE },
  }),
  'GET /knowledge-bases/k1/documents': () => ({ status: 200, body: [document] }),
  [LIST]: () => ({ status: 200, body: turns.length ? [summary] : [] }),
  'GET /conversations/c1': () => ({ status: 200, body: { ...summary, turns } }),
})

test('asking opens the answer, with the quote beside the statement', async () => {
  const turns: Turn[] = []
  const calls = fakeApi({
    ...api(turns),
    [ASK]: ({ question = '' }) => {
      turns.push(makeTurn({ question }))
      return { status: 201, body: turns[0] }
    },
    'GET /documents/d1': () => ({ status: 200, body: document }),
    'GET /documents/d1/passages?offset=0&limit=20': () => ({
      status: 200,
      body: {
        total: 3,
        items: [0, 1, 2].map((position) => ({
          position,
          page_start: 7,
          page_end: 7,
          heading: null,
          token_count: 9,
          text: position === 2 ? `Staff receive ${QUOTE} each year.` : `Text ${position}`,
        })),
      },
    }),
  })
  renderApp('/knowledge-bases/k1')
  const box = await screen.findByLabelText('Ask a question about these documents')
  await userEvent.type(box, '   {Enter}')
  expect(calls).not.toContain(ASK)

  await userEvent.type(box, 'How much leave?{Enter}')
  expect(await screen.findByRole('heading', { name: 'Answers from Policies' })).toBeInTheDocument()
  expect(screen.getByRole('heading', { name: 'How much leave?' })).toBeInTheDocument()
  expect(screen.getByText('Full-time staff get 24 days.')).toBeInTheDocument()
  expect(screen.getByText(QUOTE).tagName).toBe('MARK')
  expect(screen.queryByText(/may be incomplete/)).not.toBeInTheDocument()
  expect(calls.filter((call) => call === ASK)).toHaveLength(1)

  await userEvent.click(screen.getByRole('link', { name: 'handbook.pdf, page 7' }))
  const highlighted = await screen.findByText(QUOTE)
  expect(highlighted.tagName).toBe('MARK')
  expect(highlighted.closest('li')).toHaveAttribute('aria-current', 'true')
})

test('says plainly when there is no answer, part of one, or the source is gone', async () => {
  const deleted = { text: 'Nobody works on Sunday.', citations: [] }
  fakeApi(
    api([
      makeTurn({ claims: [], complete: false }),
      makeTurn({ id: 't2', question: 'And weekends?', claims: [deleted], complete: false }),
    ]),
  )
  renderApp('/conversations/c1')
  const [none, partial] = await screen.findAllByRole('article')
  expect(within(none!).getByText('These documents don’t answer this.')).toBeInTheDocument()
  expect(within(partial!).getByText(/This answer may be incomplete/)).toBeInTheDocument()
  expect(within(partial!).getByText(/supported this was deleted/)).toBeInTheDocument()
})

test('a failed follow-up keeps the question, and the next try moves to the answer', async () => {
  const turns = [makeTurn()]
  const bodies: Record<string, string>[] = []
  fakeApi({
    ...api(turns),
    [ASK]: (body) => {
      bodies.push(body)
      if (bodies.length === 1) return failure(503, 'answer_unavailable', 'Try again soon.')
      return { status: 201, body: makeTurn({ id: 't2', question: 'Part-time?' }) }
    },
  })
  renderApp('/conversations/c1')
  const box = await screen.findByLabelText('Ask a follow-up question')
  await userEvent.type(box, 'Part-time?{Enter}')
  expect(await screen.findByRole('alert')).toHaveTextContent('Try again soon.')
  expect(box).toHaveValue('Part-time?')

  await userEvent.click(screen.getByRole('button', { name: 'Ask' }))
  await waitFor(() => expect(screen.getByRole('heading', { name: 'Part-time?' })).toHaveFocus())
  expect(box).toHaveValue('')
  expect(bodies[1]).toEqual({ question: 'Part-time?', conversation_id: 'c1' })
})

test('earlier questions are listed, and a conversation can be deleted', async () => {
  const turns = [makeTurn()]
  fakeApi({
    ...api(turns),
    'DELETE /conversations/c1': () => {
      turns.length = 0
      return { status: 204 }
    },
  })
  renderApp('/knowledge-bases/k1')
  await userEvent.click(await screen.findByRole('link', { name: 'How much leave?' }))
  const openers = await screen.findAllByRole('button', { name: 'Delete conversation' })
  await userEvent.click(openers[0]!)
  const dialog = screen.getByRole('dialog')
  await userEvent.click(within(dialog).getByRole('button', { name: 'Delete conversation' }))
  expect(await screen.findByLabelText('Ask a question about these documents')).toBeInTheDocument()
  await waitFor(() =>
    expect(screen.queryByRole('link', { name: 'How much leave?' })).not.toBeInTheDocument(),
  )
})
