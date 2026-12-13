import type { Ref } from 'react'
import { Link } from 'react-router'
import type { Citation, Turn } from '../api/conversations'

/** A question and its answer. Each statement sits beside the words that support it. */
export function Answer({ turn, headingRef }: { turn: Turn; headingRef?: Ref<HTMLHeadingElement> }) {
  return (
    <article className="border border-line bg-sheet">
      <h2
        ref={headingRef}
        tabIndex={-1}
        className="px-5 pt-6 pb-5 text-2xl leading-snug font-bold whitespace-pre-line wrap-anywhere outline-none sm:px-7"
      >
        {turn.question}
      </h2>
      {turn.claims.length === 0 ? (
        <div className="border-t border-line px-5 py-6 sm:px-7">
          <p className="text-lg font-semibold">These documents don’t answer this.</p>
          <p className="mt-1 max-w-[38rem] text-muted">
            Knowra found nothing it could support with a quote. Try other words, or upload a document
            that covers it.
          </p>
        </div>
      ) : (
        <ol>
          {turn.claims.map((claim, index) => (
            <li
              key={index}
              className="grid gap-x-10 gap-y-4 border-t border-line px-5 py-6 sm:px-7 md:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]"
            >
              <p className="text-lg leading-relaxed wrap-anywhere">{claim.text}</p>
              <div className="space-y-4">
                {claim.citations.map((citation, number) => (
                  <Evidence key={number} citation={citation} />
                ))}
                {claim.citations.length === 0 && (
                  <p className="text-sm text-muted">The document that supported this was deleted.</p>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}
      {turn.claims.length > 0 && !turn.complete && (
        <p className="border-t border-line px-5 py-4 text-muted sm:px-7">
          This answer may be incomplete. Knowra leaves out anything it can’t support with a quote.
        </p>
      )}
    </article>
  )
}

function Evidence({ citation }: { citation: Citation }) {
  const { document_id, filename, quote, passage_position, page, heading } = citation
  return (
    <figure>
      <blockquote className="leading-relaxed wrap-anywhere">
        <mark className="bg-evidence box-decoration-clone px-1 py-0.5 text-ink">{quote}</mark>
      </blockquote>
      <figcaption className="mt-1 text-sm">
        <Link
          to={`/documents/${document_id}?passage=${passage_position + 1}`}
          state={{ quote }}
          className="inline-block py-1 font-semibold text-link underline underline-offset-4 wrap-anywhere"
        >
          {[filename, page !== null && `page ${page}`, heading].filter(Boolean).join(', ')}
        </Link>
      </figcaption>
    </figure>
  )
}
