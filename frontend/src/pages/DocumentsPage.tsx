import { useRef } from 'react'
import { Link, useSearchParams } from 'react-router'
import { isInProgress, useAllDocuments, type KnowledgeDocument } from '../api/documents'
import { useKnowledgeBaseNames } from '../api/knowledgeBases'
import { Button, buttonClass } from '../components/Button'
import { DocumentList } from '../components/DocumentList'
import { Field } from '../components/Field'
import { formatCount } from '../components/format'
import { LoadError } from '../components/LoadError'
import { Select } from '../components/Select'

const STATUSES: Record<string, { label: string; matches: (document: KnowledgeDocument) => boolean }> =
  {
    ready: { label: 'Ready to search', matches: ({ status }) => status === 'ready' },
    processing: { label: 'Being processed', matches: isInProgress },
    failed: { label: 'Not processed', matches: ({ status }) => status === 'failed' },
  }

export function DocumentsPage() {
  const { data, error, refetch, isFetching } = useAllDocuments()
  const names = useKnowledgeBaseNames()
  // Filters live in the address, so that Back and shared links keep them.
  const [params, setParams] = useSearchParams()
  const heading = useRef<HTMLHeadingElement>(null)
  const name = params.get('name') ?? ''
  const status = params.get('status') ?? ''
  const kbId = params.get('knowledge-base') ?? ''

  const setFilter = (key: string, value: string) => {
    setParams(
      (current) => {
        if (value) current.set(key, value)
        else current.delete(key)
        return current
      },
      { replace: true },
    )
  }
  const shown = data?.filter(
    (document) =>
      document.filename.toLowerCase().includes(name.trim().toLowerCase()) &&
      (STATUSES[status]?.matches(document) ?? true) &&
      (!kbId || document.knowledge_base_id === kbId),
  )

  return (
    <section className="py-10 sm:py-14">
      <title>Documents | Knowra</title>
      <h1 ref={heading} tabIndex={-1} className="text-4xl font-bold tracking-tight outline-none">
        Documents
      </h1>
      <p className="mt-2 max-w-[38rem] text-muted">
        Every file you have uploaded. To add more, open a knowledge base.
      </p>

      {error && !data && (
        <LoadError error={error} onRetry={() => void refetch()} retrying={isFetching} />
      )}
      {!error && !data && <p className="mt-10 text-muted">Loading documents…</p>}
      {data?.length === 0 && (
        <div className="mt-10 border border-line bg-sheet px-6 py-10 sm:px-10">
          <h2 className="text-xl font-bold">No documents yet</h2>
          <p className="mt-2 max-w-[34rem] text-muted">
            Open or create a knowledge base, then add PDF, Word or text files to it.
          </p>
          <Link to="/knowledge-bases" className={`mt-6 ${buttonClass('primary')}`}>
            Go to knowledge bases
          </Link>
        </div>
      )}
      {shown && data && data.length > 0 && (
        <>
          <div className="mt-8 grid gap-4 sm:grid-cols-3">
            <Field
              label="File name"
              type="search"
              autoComplete="off"
              value={name}
              onChange={(event) => setFilter('name', event.target.value)}
            />
            <Select
              label="Status"
              value={status in STATUSES ? status : ''}
              onChange={(event) => setFilter('status', event.target.value)}
            >
              <option value="">Any status</option>
              {Object.entries(STATUSES).map(([value, { label }]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </Select>
            <Select
              label="Knowledge base"
              value={names?.has(kbId) ? kbId : ''}
              onChange={(event) => setFilter('knowledge-base', event.target.value)}
            >
              <option value="">Any knowledge base</option>
              {[...(names ?? [])].map(([id, label]) => (
                <option key={id} value={id}>
                  {label}
                </option>
              ))}
            </Select>
          </div>
          <div className="mt-8 flex flex-wrap items-baseline gap-x-5">
            <div role="status">
              <h2 className="text-xl font-bold">
                {shown.length === data.length
                  ? formatCount(data.length, 'document')
                  : `${shown.length} of ${formatCount(data.length, 'document')}`}
              </h2>
            </div>
            {(name || status || kbId) && (
              <Button variant="text" className="-mx-2" onClick={() => setParams({}, { replace: true })}>
                Clear filters
              </Button>
            )}
          </div>
          {shown.length > 0 ? (
            <DocumentList
              documents={shown}
              knowledgeBases={names}
              onDeleted={() => heading.current?.focus()}
            />
          ) : (
            <p className="mt-3 text-muted">No documents match these filters.</p>
          )}
        </>
      )}
    </section>
  )
}
