import { useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import { ApiError } from '../api/client'
import {
  useDeleteDocument,
  useDocuments,
  useRetryDocument,
  type KnowledgeDocument,
} from '../api/documents'
import { useKnowledgeBase } from '../api/knowledgeBases'
import { AskForm } from '../components/AskForm'
import { Button } from '../components/Button'
import { ConfirmDelete } from '../components/ConfirmDelete'
import { DocumentStatus } from '../components/DocumentStatus'
import { EarlierQuestions } from '../components/EarlierQuestions'
import { formatCount, formatDate, formatSize } from '../components/format'
import { SearchPanel } from '../components/SearchPanel'
import { LoadError } from '../components/LoadError'
import { UploadArea } from '../components/UploadArea'
import { NotFoundPage } from './NotFoundPage'

export function KnowledgeBasePage() {
  const { kbId = '' } = useParams()
  const navigate = useNavigate()
  const knowledgeBase = useKnowledgeBase(kbId)
  const documents = useDocuments(kbId)
  const [deleting, setDeleting] = useState<KnowledgeDocument | null>(null)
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
            <ul className="mt-4 divide-y divide-line border border-line bg-sheet">
              {documents.data.map((document) => (
                <DocumentRow
                  key={document.id}
                  document={document}
                  onDelete={() => setDeleting(document)}
                />
              ))}
            </ul>
          )}
        </>
      )}

      {deleting && (
        <DeleteDocument
          document={deleting}
          onClose={() => setDeleting(null)}
          onDeleted={() => {
            setDeleting(null)
            requestAnimationFrame(() => heading.current?.focus())
          }}
        />
      )}
    </section>
  )
}

function DocumentRow({ document, onDelete }: { document: KnowledgeDocument; onDelete: () => void }) {
  const retry = useRetryDocument(document.id)
  return (
    <li className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2 px-5 py-4 sm:px-7">
      <div className="min-w-0 flex-[1_1_20rem]">
        <h3 className="font-bold wrap-anywhere">
          <Link
            to={`/documents/${document.id}`}
            className="inline-block py-1 hover:text-link hover:underline"
          >
            {document.filename}
          </Link>
        </h3>
        <p>
          <DocumentStatus document={document} />
        </p>
        <p className="mt-1 text-sm text-muted">
          {formatSize(document.size_bytes)}
          {document.page_count !== null && `, ${formatCount(document.page_count, 'page')}`}, added{' '}
          {formatDate(document.created_at)}
        </p>
        {retry.error && (
          <p role="alert" className="mt-1 text-sm text-danger">
            {retry.error.message}
          </p>
        )}
      </div>
      <div className="-ml-2 flex gap-2 sm:ml-0">
        {document.status === 'failed' && (
          <Button
            variant="text"
            aria-label={`Try ${document.filename} again`}
            disabled={retry.isPending}
            onClick={() => retry.mutate()}
          >
            Try again
          </Button>
        )}
        <Button variant="text" aria-label={`Delete ${document.filename}`} onClick={onDelete}>
          Delete
        </Button>
      </div>
    </li>
  )
}

interface DeleteDocumentProps {
  document: KnowledgeDocument
  onClose: () => void
  onDeleted: () => void
}

function DeleteDocument({ document, onClose, onDeleted }: DeleteDocumentProps) {
  const remove = useDeleteDocument(document)
  return (
    <ConfirmDelete
      name={document.filename}
      warning="The file and everything read from it are deleted, including its quotes in earlier answers. This can’t be undone."
      action="Delete document"
      error={remove.error}
      pending={remove.isPending}
      onConfirm={() => remove.mutate(undefined, { onSuccess: onDeleted })}
      onClose={onClose}
    />
  )
}
