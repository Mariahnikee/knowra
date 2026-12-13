import { Link } from 'react-router'
import { useKnowledgeBaseNames } from '../api/knowledgeBases'
import { useOverview, type Overview } from '../api/overview'
import { buttonClass } from '../components/Button'
import { ConversationList } from '../components/ConversationList'
import { DocumentStatus } from '../components/DocumentStatus'
import { LoadError } from '../components/LoadError'

export function DashboardPage() {
  const { data, error, refetch, isFetching } = useOverview()
  return (
    <section className="py-10 sm:py-14">
      <title>Dashboard | Knowra</title>
      <h1 className="text-4xl font-bold tracking-tight">Dashboard</h1>
      {error && !data && (
        <LoadError error={error} onRetry={() => void refetch()} retrying={isFetching} />
      )}
      {!error && !data && <p className="mt-10 text-muted">Loading your dashboard…</p>}
      {data && (data.knowledge_bases === 0 ? <GettingStarted /> : <Loaded overview={data} />)}
    </section>
  )
}

function GettingStarted() {
  return (
    <div className="mt-10 border border-line bg-sheet px-6 py-10 sm:px-10">
      <h2 className="text-xl font-bold">Set up your first knowledge base</h2>
      <p className="mt-2 max-w-[36rem] text-muted">
        A knowledge base holds documents that belong together. Create one, add a PDF, Word or text
        file, then ask a question about it.
      </p>
      <Link to="/knowledge-bases" className={`mt-6 ${buttonClass('primary')}`}>
        Go to knowledge bases
      </Link>
    </div>
  )
}

function Loaded({ overview }: { overview: Overview }) {
  const { documents } = overview
  const names = useKnowledgeBaseNames()
  return (
    <div className="mt-8 grid items-start gap-x-12 gap-y-12 lg:grid-cols-[19rem_minmax(0,1fr)]">
      <div className="border border-line bg-sheet px-5 py-3 sm:px-6">
        <Count label="Documents uploaded" value={documents.total} to="/documents" strong />
        <Count label="Ready to search" value={documents.ready} to="/documents?status=ready" />
        <Count
          label="Being processed"
          value={documents.queued + documents.processing}
          to="/documents?status=processing"
        />
        <Count
          label="Not processed"
          value={documents.failed}
          to="/documents?status=failed"
          danger={documents.failed > 0}
        />
        <Count label="Questions in history" value={overview.questions} to="/history" strong />
        <Count label="Knowledge bases" value={overview.knowledge_bases} to="/knowledge-bases" strong />
      </div>

      <div className="min-w-0 space-y-12">
        <section>
          <SectionHeading title="Recent questions" to="/history" all="All questions" />
          {overview.recent_conversations.length > 0 ? (
            <ConversationList conversations={overview.recent_conversations} knowledgeBases={names} />
          ) : (
            <p className="mt-3 text-muted">
              {documents.ready > 0
                ? 'Open a knowledge base to ask your first question.'
                : 'You can ask questions once a document is ready.'}
            </p>
          )}
        </section>
        <section>
          <SectionHeading title="Recent documents" to="/documents" all="All documents" />
          {overview.recent_documents.length > 0 ? (
            <ul className="mt-3 divide-y divide-line border border-line bg-sheet">
              {overview.recent_documents.map((document) => (
                <li key={document.id} className="px-5 py-3 sm:px-7">
                  <Link
                    to={`/documents/${document.id}`}
                    className="inline-block py-1 font-semibold wrap-anywhere hover:text-link hover:underline"
                  >
                    {document.filename}
                  </Link>
                  <p className="text-sm">
                    <DocumentStatus document={document} />
                  </p>
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-3 text-muted">Open a knowledge base to upload your first document.</p>
          )}
        </section>
      </div>
    </div>
  )
}

function SectionHeading({ title, to, all }: { title: string; to: string; all: string }) {
  return (
    <div className="flex flex-wrap items-baseline justify-between gap-x-6">
      <h2 className="text-xl font-bold">{title}</h2>
      <Link to={to} className="py-2 font-semibold text-link underline underline-offset-4">
        {all}
      </Link>
    </div>
  )
}

interface CountProps {
  label: string
  value: number
  to: string
  strong?: boolean
  danger?: boolean
}

function Count({ label, value, to, strong, danger }: CountProps) {
  return (
    <Link
      to={to}
      className={`flex min-h-11 items-center justify-between gap-4 hover:text-link hover:underline ${
        strong ? 'border-t border-line font-bold first:border-t-0' : 'pl-4'
      } ${danger ? 'text-danger' : ''}`}
    >
      <span>{label}</span>{' '}
      <span className="tabular-nums">{value.toLocaleString()}</span>
    </Link>
  )
}
