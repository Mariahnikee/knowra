import type { KnowledgeDocument } from '../api/documents'
import { formatCount } from './format'

/** What has happened to a document so far, in words. */
export function DocumentStatus({ document }: { document: KnowledgeDocument }) {
  switch (document.status) {
    case 'queued':
      return <span className="text-muted">Waiting to be processed</span>
    case 'processing':
      return <span className="text-link">Reading the text…</span>
    case 'failed':
      return (
        <span className="text-danger">
          <strong>Not processed.</strong> {document.failure?.message}
        </span>
      )
    case 'ready':
      return (
        <span className="text-ok">
          Text ready, {formatCount(document.passage_count ?? 0, 'passage')}
        </span>
      )
  }
}
