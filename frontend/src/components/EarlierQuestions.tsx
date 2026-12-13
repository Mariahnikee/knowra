import { useState } from 'react'
import { Link } from 'react-router'
import { useConversations } from '../api/conversations'
import { Button } from './Button'
import { formatDate } from './format'
import { LoadError } from './LoadError'

const SHOWN_AT_FIRST = 5

export function EarlierQuestions({ kbId }: { kbId: string }) {
  const { data, error, refetch, isFetching } = useConversations(kbId)
  const [showAll, setShowAll] = useState(false)
  if (error && !data) {
    return <LoadError error={error} onRetry={() => void refetch()} retrying={isFetching} />
  }
  if (!data?.length) return null
  return (
    <section>
      <h2 className="text-xl font-bold">Earlier questions</h2>
      <ul className="mt-3 divide-y divide-line border border-line bg-sheet">
        {(showAll ? data : data.slice(0, SHOWN_AT_FIRST)).map((conversation) => (
          <li
            key={conversation.id}
            className="flex flex-wrap items-baseline justify-between gap-x-6 px-5 py-3 sm:px-7"
          >
            <Link
              to={`/conversations/${conversation.id}`}
              className="min-w-0 flex-[1_1_18rem] py-1 font-semibold wrap-anywhere hover:text-link hover:underline"
            >
              {conversation.title}
            </Link>
            <span className="text-sm text-muted">{formatDate(conversation.updated_at)}</span>
          </li>
        ))}
      </ul>
      {!showAll && data.length > SHOWN_AT_FIRST && (
        <Button variant="text" className="-mx-2 mt-1" onClick={() => setShowAll(true)}>
          Show all {data.length}
        </Button>
      )}
    </section>
  )
}
