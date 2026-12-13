import { useCallback, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ApiError } from '../api/client'
import { useConversation, useDeleteConversation, type Conversation } from '../api/conversations'
import { useKnowledgeBase } from '../api/knowledgeBases'
import { Answer } from '../components/Answer'
import { AskForm } from '../components/AskForm'
import { Button } from '../components/Button'
import { ConfirmDelete } from '../components/ConfirmDelete'
import { LoadError } from '../components/LoadError'
import { NotFoundPage } from './NotFoundPage'

export function ConversationPage() {
  const { conversationId = '' } = useParams()
  const { data, error, refetch, isFetching } = useConversation(conversationId)

  if (error instanceof ApiError && (error.status === 404 || error.status === 422)) {
    return <NotFoundPage />
  }
  if (error && !data) {
    return <LoadError error={error} onRetry={() => void refetch()} retrying={isFetching} />
  }
  if (!data) return <p className="py-16 text-muted">Loading…</p>
  return <Loaded key={data.id} conversation={data} />
}

function Loaded({ conversation }: { conversation: Conversation }) {
  const navigate = useNavigate()
  const knowledgeBase = useKnowledgeBase(conversation.knowledge_base_id)
  const remove = useDeleteConversation(conversation.id)
  const [deleting, setDeleting] = useState(false)
  const [newest, setNewest] = useState<string | null>(null)
  const showNewest = useCallback((heading: HTMLHeadingElement | null) => {
    heading?.focus({ preventScroll: true })
    heading?.scrollIntoView({ block: 'start' })
  }, [])
  const home = `/knowledge-bases/${conversation.knowledge_base_id}`

  return (
    <section className="py-10 sm:py-14">
      <title>{`${conversation.title} | Knowra`}</title>
      <div className="flex flex-wrap items-center justify-between gap-x-6">
        <Link
          to={home}
          className="inline-block py-2 font-semibold text-link underline underline-offset-4"
        >
          Back to the knowledge base
        </Link>
        <Button variant="text" className="-mx-2" onClick={() => setDeleting(true)}>
          Delete conversation
        </Button>
      </div>
      <h1 className="mt-2 text-3xl font-bold tracking-tight wrap-anywhere sm:text-4xl">
        {knowledgeBase.data ? `Answers from ${knowledgeBase.data.name}` : 'Answers'}
      </h1>
      <p className="mt-2 max-w-[42rem] text-muted">
        The answers are written by AI. Every highlighted quote was found word for word in your
        document, so check it before you rely on a statement.
      </p>

      <div className="mt-8 space-y-6">
        {conversation.turns.map((turn) => (
          <Answer
            key={turn.id}
            turn={turn}
            headingRef={turn.id === newest ? showNewest : undefined}
          />
        ))}
      </div>

      <div className="mt-10">
        <AskForm
          kbId={conversation.knowledge_base_id}
          conversationId={conversation.id}
          label="Ask a follow-up question"
          onAnswered={(turn) => setNewest(turn.id)}
        />
      </div>

      {deleting && (
        <ConfirmDelete
          name={conversation.title}
          warning="The questions and answers in this conversation are deleted. Your documents stay. This can’t be undone."
          action="Delete conversation"
          error={remove.error}
          pending={remove.isPending}
          onConfirm={() => remove.mutate(undefined, { onSuccess: () => void navigate(home) })}
          onClose={() => setDeleting(false)}
        />
      )}
    </section>
  )
}
