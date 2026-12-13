import { useCallback } from 'react'
import { Link, useLocation, useParams, useSearchParams } from 'react-router'
import { ApiError } from '../api/client'
import {
  PASSAGES_PER_PAGE,
  useDocument,
  usePassages,
  useRetryDocument,
  type KnowledgeDocument,
} from '../api/documents'
import { Button, buttonClass } from '../components/Button'
import { DocumentStatus } from '../components/DocumentStatus'
import { formatCount, formatDate, formatPages, formatSize } from '../components/format'
import { LoadError } from '../components/LoadError'
import { NotFoundPage } from './NotFoundPage'

export function DocumentPage() {
  const { documentId = '' } = useParams()
  const { data: document, error, refetch, isFetching } = useDocument(documentId)
  const retry = useRetryDocument(documentId)

  if (error instanceof ApiError && (error.status === 404 || error.status === 422)) {
    return <NotFoundPage />
  }
  if (error && !document) {
    return <LoadError error={error} onRetry={() => void refetch()} retrying={isFetching} />
  }
  if (!document) return <p className="py-16 text-muted">Loading…</p>

  return (
    <article className="py-10 sm:py-14">
      <title>{`${document.filename} | Knowra`}</title>
      <Link
        to={`/knowledge-bases/${document.knowledge_base_id}`}
        className="inline-block py-2 font-semibold text-link underline underline-offset-4"
      >
        Back to the knowledge base
      </Link>
      <div className="mt-2 flex flex-wrap items-start justify-between gap-x-8 gap-y-4">
        <div className="min-w-0 flex-[1_1_24rem]">
          <h1 className="text-3xl font-bold tracking-tight wrap-anywhere sm:text-4xl">
            {document.filename}
          </h1>
          <p role="status" className="mt-3">
            <DocumentStatus document={document} />
          </p>
          <p className="mt-1 text-sm text-muted">
            {formatSize(document.size_bytes)}
            {document.page_count !== null && `, ${formatCount(document.page_count, 'page')}`}, added{' '}
            {formatDate(document.created_at)}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          {document.status === 'failed' && (
            <Button disabled={retry.isPending} onClick={() => retry.mutate()}>
              {retry.isPending ? 'Trying…' : 'Try again'}
            </Button>
          )}
          <a href={`/api/documents/${document.id}/file`} download className={buttonClass('secondary')}>
            Download original
          </a>
        </div>
      </div>
      {retry.error && (
        <p role="alert" className="mt-3 text-danger">
          {retry.error.message}
        </p>
      )}
      {document.status === 'ready' && <Passages document={document} />}
    </article>
  )
}

function Passages({ document }: { document: KnowledgeDocument }) {
  const [params, setParams] = useSearchParams()
  // Passed by the link in an answer, so that no document text ends up in the address.
  const state: unknown = useLocation().state
  const quote =
    typeof state === 'object' && state && 'quote' in state && typeof state.quote === 'string'
      ? state.quote
      : null
  // Counted from 1 in the address, for people who read or share it.
  const requested = Number(params.get('passage'))
  const target = Number.isInteger(requested) && requested > 0 ? requested - 1 : null
  const offset = Math.floor((target ?? 0) / PASSAGES_PER_PAGE) * PASSAGES_PER_PAGE
  const showTarget = useCallback((item: HTMLLIElement | null) => {
    item?.focus({ preventScroll: true })
    item?.scrollIntoView({ block: 'center' })
  }, [])
  const { data, error, refetch, isFetching } = usePassages(document.id, offset)

  if (error && !data) {
    return <LoadError error={error} onRetry={() => void refetch()} retrying={isFetching} />
  }
  if (!data) return <p className="mt-10 text-muted">Loading passages…</p>

  const last = offset + data.items.length
  const move = (to: number) => {
    setParams({ passage: String(to + 1) })
  }
  return (
    <section className="mt-10 max-w-3xl">
      <h2 className="text-xl font-bold">Passages</h2>
      <p className="mt-1 text-muted">
        Knowra splits a document into passages so it can find the right one. Neighbouring passages
        can repeat a sentence or two.
      </p>
      <ol className="mt-5 border border-line bg-sheet">
        {data.items.map((passage) => (
          <li
            key={passage.position}
            {...(passage.position === target && { ref: showTarget, tabIndex: -1, 'aria-current': true })}
            className="border-b border-line px-5 py-5 outline-none last:border-b-0 aria-[current=true]:shadow-[inset_4px_0_0_var(--color-link)] sm:px-7"
          >
            <p className="flex flex-wrap justify-between gap-x-4 text-sm text-muted">
              <span className="wrap-anywhere">
                {[formatPages(passage), passage.heading].filter(Boolean).join(', ') ||
                  `Passage ${passage.position + 1}`}
              </span>
              <span>{formatCount(passage.token_count, 'token')}</span>
            </p>
            <p className="mt-2 leading-relaxed whitespace-pre-line wrap-anywhere">
              <PassageText text={passage.text} quote={passage.position === target ? quote : null} />
            </p>
          </li>
        ))}
      </ol>
      {data.total > PASSAGES_PER_PAGE && (
        <nav aria-label="Passages" className="mt-5 flex flex-wrap items-center gap-4">
          <Button
            variant="secondary"
            disabled={offset === 0}
            onClick={() => move(offset - PASSAGES_PER_PAGE)}
          >
            Previous
          </Button>
          <span>
            {offset + 1}–{last} of {data.total}
          </span>
          <Button variant="secondary" disabled={last >= data.total} onClick={() => move(last)}>
            Next
          </Button>
        </nav>
      )}
    </section>
  )
}

function PassageText({ text, quote }: { text: string; quote: string | null }) {
  const start = quote ? text.indexOf(quote) : -1
  if (!quote || start < 0) return text
  return (
    <>
      {text.slice(0, start)}
      <mark className="bg-evidence box-decoration-clone py-0.5 text-ink">{quote}</mark>
      {text.slice(start + quote.length)}
    </>
  )
}
