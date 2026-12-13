import { Link, useSearchParams } from 'react-router'
import { useHistory } from '../api/conversations'
import { useKnowledgeBaseNames } from '../api/knowledgeBases'
import { Button, buttonClass } from '../components/Button'
import { ConversationList } from '../components/ConversationList'
import { Field } from '../components/Field'
import { LoadError } from '../components/LoadError'

export function HistoryPage() {
  const [params, setParams] = useSearchParams()
  const search = params.get('search') ?? ''
  const history = useHistory(search)
  const names = useKnowledgeBaseNames()
  const conversations = history.data?.pages.flat()

  return (
    <section className="py-10 sm:py-14">
      <title>History | Knowra</title>
      <h1 className="text-4xl font-bold tracking-tight">History</h1>
      <p className="mt-2 max-w-[38rem] text-muted">
        Your saved conversations, each listed by its first question.
      </p>
      {(search || conversations?.length !== 0) && (
        <form
          role="search"
          // A new address, such as Back, must refill the field.
          key={search}
          className="mt-8 flex max-w-2xl flex-wrap items-end gap-3"
          onSubmit={(event) => {
            event.preventDefault()
            const value = new FormData(event.currentTarget).get('search')
            const text = typeof value === 'string' ? value.trim() : ''
            setParams(text ? { search: text } : {})
          }}
        >
          <div className="flex-[1_1_16rem]">
            <Field
              label="Find words in your questions"
              name="search"
              type="search"
              autoComplete="off"
              maxLength={200}
              defaultValue={search}
            />
          </div>
          <Button type="submit" variant="secondary">
            Search
          </Button>
          {search && (
            <Button variant="text" onClick={() => setParams({})}>
              Show all
            </Button>
          )}
        </form>
      )}

      {history.isPending && <p className="mt-10 text-muted">Loading history…</p>}
      {history.error && !history.data && (
        <LoadError
          error={history.error}
          onRetry={() => void history.refetch()}
          retrying={history.isFetching}
        />
      )}
      {conversations?.length === 0 &&
        (search ? (
          <p role="status" className="mt-8">
            No question contains “{search}”.
          </p>
        ) : (
          <div className="mt-10 border border-line bg-sheet px-6 py-10 sm:px-10">
            <h2 className="text-xl font-bold">No questions yet</h2>
            <p className="mt-2 max-w-[34rem] text-muted">
              Questions you ask in a knowledge base are saved here with their answers.
            </p>
            <Link to="/knowledge-bases" className={`mt-6 ${buttonClass('primary')}`}>
              Go to knowledge bases
            </Link>
          </div>
        ))}
      {conversations && conversations.length > 0 && (
        <div className="mt-8">
          <ConversationList conversations={conversations} knowledgeBases={names} />
          {history.data && history.error && (
            <p role="alert" className="mt-4 text-danger">
              {history.error.message}
            </p>
          )}
          {history.hasNextPage && (
            <Button
              variant="secondary"
              className="mt-5"
              disabled={history.isFetchingNextPage}
              onClick={() => void history.fetchNextPage()}
            >
              {history.isFetchingNextPage ? 'Loading…' : 'Show older conversations'}
            </Button>
          )}
        </div>
      )}
    </section>
  )
}
