import { useState } from 'react'
import { Link } from 'react-router'
import { useDeleteDocument, useRetryDocument, type KnowledgeDocument } from '../api/documents'
import { Button } from './Button'
import { ConfirmDelete } from './ConfirmDelete'
import { DocumentStatus } from './DocumentStatus'
import { formatCount, formatDate, formatSize } from './format'

interface DocumentListProps {
  documents: KnowledgeDocument[]
  /** Names by ID. Given when the list mixes knowledge bases. */
  knowledgeBases?: Map<string, string>
  /** Called after a deletion, since the button that had focus is gone. */
  onDeleted: () => void
}

export function DocumentList({ documents, knowledgeBases, onDeleted }: DocumentListProps) {
  const [deleting, setDeleting] = useState<KnowledgeDocument | null>(null)
  return (
    <>
      <ul className="mt-4 divide-y divide-line border border-line bg-sheet">
        {documents.map((document) => (
          <DocumentRow
            key={document.id}
            document={document}
            knowledgeBase={knowledgeBases?.get(document.knowledge_base_id)}
            onDelete={() => setDeleting(document)}
          />
        ))}
      </ul>
      {deleting && (
        <DeleteDocument
          document={deleting}
          onClose={() => setDeleting(null)}
          onDeleted={() => {
            setDeleting(null)
            requestAnimationFrame(onDeleted)
          }}
        />
      )}
    </>
  )
}

interface DocumentRowProps {
  document: KnowledgeDocument
  knowledgeBase?: string
  onDelete: () => void
}

function DocumentRow({ document, knowledgeBase, onDelete }: DocumentRowProps) {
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
          {knowledgeBase && (
            <>
              {' '}
              to{' '}
              <Link
                to={`/knowledge-bases/${document.knowledge_base_id}`}
                className="inline-block py-1 text-link underline underline-offset-4 wrap-anywhere"
              >
                {knowledgeBase}
              </Link>
            </>
          )}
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
