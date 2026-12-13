import { useRef } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ApiError } from '../api/client'
import { useDocuments } from '../api/documents'
import { useKnowledgeBase } from '../api/knowledgeBases'
import { AskForm } from '../components/AskForm'
import { DocumentList } from '../components/DocumentList'
import { EarlierQuestions } from '../components/EarlierQuestions'
import { formatCount } from '../components/format'
import { SearchPanel } from '../components/SearchPanel'
import { LoadError } from '../components/LoadError'
import { UploadArea } from '../components/UploadArea'
import { NotFoundPage } from './NotFoundPage'

export function KnowledgeBasePage() {
  const { kbId = '' } = useParams()
  const navigate = useNavigate()
  const knowledgeBase = useKnowledgeBase(kbId)
  const documents = useDocuments(kbId)
  const heading = useRef<HTMLHeadingElement>(null)

  const { error } = knowledgeBase
  if (error instanceof ApiError && (error.status === 404 || error.status === 422)) {
    return <NotFoundPage />
  }
  if (error && !knowledgeBase.data) {
    return (
      <LoadError
        error={error}
        onRetry={() => void knowledgeBase.refetch()}
        retrying={knowledgeBase.isFetching}
      />
    )
  }
  if (!knowledgeBase.data) return <p className="py-16 text-muted">Loading…</p>

  const { name, description } = knowledgeBase.data
  return (
    <section className="py-10 sm:py-14">
      <title>{`${name} | Knowra`}</title>
      <Link
        to="/knowledge-bases"
        className="inline-block py-2 font-semibold text-link underline underline-offset-4"
      >
        All knowledge bases
      </Link>
      <h1
        ref={heading}
        tabIndex={-1}
        className="mt-2 text-4xl font-bold tracking-tight wrap-anywhere outline-none"
      >
        {name}
      </h1>
      {description && <p className="mt-2 max-w-[38rem] text-muted wrap-anywhere">{description}</p>}

      {documents.data?.some(({ status }) => status === 'ready') && (
        <div className="mt-8 space-y-10">
          <AskForm
            key={kbId}
            kbId={kbId}
            label="Ask a question about these documents"
            onAnswered={(turn) => void navigate(`/conversations/${turn.conversation_id}`)}
          />
          <EarlierQuestions kbId={kbId} />
          <SearchPanel key={`search-${kbId}`} kbId={kbId} />
        </div>
      )}

      <div className="mt-10">
        <UploadArea kbId={kbId} />
      </div>

      {documents.isPending && <p className="mt-10 text-muted">Loading documents…</p>}
      {documents.error && !documents.data && (
        <LoadError
          error={documents.error}
          onRetry={() => void documents.refetch()}
          retrying={documents.isFetching}
        />
      )}
      {documents.data && (
        <>
          <h2 className="mt-10 text-xl font-bold">
            {documents.data.length === 0
              ? 'No documents yet'
              : formatCount(documents.data.length, 'document')}
          </h2>
          {documents.data.length > 0 && (
            <DocumentList
              documents={documents.data}
              onDeleted={() => heading.current?.focus()}
            />
          )}
        </>
      )}
    </section>
  )
}
