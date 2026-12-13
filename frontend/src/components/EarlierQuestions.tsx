import { useState } from 'react'
import { useConversations } from '../api/conversations'
import { Button } from './Button'
import { ConversationList } from './ConversationList'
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
      <ConversationList conversations={showAll ? data : data.slice(0, SHOWN_AT_FIRST)} />
      {!showAll && data.length > SHOWN_AT_FIRST && (
        <Button variant="text" className="-mx-2 mt-1" onClick={() => setShowAll(true)}>
          Show all {data.length}
        </Button>
      )}
    </section>
  )
}
