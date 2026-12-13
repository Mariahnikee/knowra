import { Link } from 'react-router'
import type { ConversationSummary } from '../api/conversations'
import { formatDate } from './format'

interface ConversationListProps {
  conversations: ConversationSummary[]
  /** Names by ID. Given when the list mixes knowledge bases. */
  knowledgeBases?: Map<string, string>
}

export function ConversationList({ conversations, knowledgeBases }: ConversationListProps) {
  return (
    <ul className="mt-3 divide-y divide-line border border-line bg-sheet">
      {conversations.map((conversation) => (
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
          <span className="text-sm text-muted wrap-anywhere">
            {[
              knowledgeBases?.get(conversation.knowledge_base_id),
              formatDate(conversation.updated_at),
            ]
              .filter(Boolean)
              .join(', ')}
          </span>
        </li>
      ))}
    </ul>
  )
}
