import type { ReactNode } from 'react'
import { Link } from 'react-router'
import { useCurrentUser } from '../api/auth'
import { buttonClass } from '../components/Button'

export function HomePage() {
  return (
    <>
      <title>Knowra: answers you can trace to the page</title>
      <div className="grid items-center gap-12 py-14 lg:grid-cols-[5fr_6fr] lg:py-24">
        <section>
          <h1 className="text-4xl leading-[1.08] font-bold tracking-tight text-balance sm:text-5xl">
            Answers you can trace to the page
          </h1>
          <p className="mt-6 max-w-[34rem] text-lg leading-relaxed text-muted">
            Knowra answers questions about your business documents and shows the passage behind each
            statement. When your documents don’t cover something, it says so.
          </p>
          <Start />
        </section>
        <SourceExample />
      </div>

      <section className="border-t border-line py-14 lg:py-20">
        <h2 className="text-3xl font-bold tracking-tight">How an answer is made</h2>
        <ol className="mt-8 grid gap-8 md:grid-cols-3 md:gap-10">
          <Step number={1} title="Read">
            You upload PDF, Word or text files. Knowra splits them into short passages and keeps
            track of PDF page numbers.
          </Step>
          <Step number={2} title="Find">
            Your question is matched with passages by meaning, so it doesn’t need the same words as
            the document. Only your own documents are searched.
          </Step>
          <Step number={3} title="Check">
            AI writes short statements with a quote for each one. Knowra looks up every quote in the
            document, and drops a statement if its quote isn’t there.
          </Step>
        </ol>
      </section>

      <section className="grid gap-10 border-t border-line py-14 lg:grid-cols-[6fr_5fr] lg:gap-16 lg:py-20">
        <div className="border border-line bg-sheet p-6 sm:p-8">
          <p className="text-sm text-muted">Question</p>
          <p className="mt-1 text-lg font-semibold">What is the maternity leave policy?</p>
          <p className="mt-6 border-t border-line pt-6 text-lg font-semibold">
            These documents don’t answer this.
          </p>
          <p className="mt-1 text-muted">
            Knowra found nothing it could support with a quote. Try other words, or upload a
            document that covers it.
          </p>
        </div>
        <div className="self-center">
          <h2 className="text-3xl font-bold tracking-tight text-balance">
            No source, no answer
          </h2>
          <p className="mt-4 max-w-[32rem] text-lg leading-relaxed text-muted">
            A missing answer is more useful than an invented one. If only part of your question can
            be supported, Knowra answers that part and tells you the rest is missing.
          </p>
          <p className="mt-4 max-w-[32rem] leading-relaxed">
            AI can still misread a real quote, so check the passage before you rely on it.
          </p>
        </div>
      </section>

      <section className="border-t border-line py-14 lg:py-20">
        <h2 className="text-3xl font-bold tracking-tight">Before you upload</h2>
        <dl className="mt-6 divide-y divide-line border-y border-line">
          <Fact term="Files">
            PDF, DOCX and TXT, up to 20 MB each. Scanned pages can’t be read yet.
          </Fact>
          <Fact term="Who can see them">
            Only your account. You can delete a document, or your whole account, at any time.
          </Fact>
          <Fact term="What is shared">
            Passages and questions are sent to Google Gemini. On its free plan, Google may review
            them, so use sample files and nothing confidential.
          </Fact>
          <Fact term="Stage">
            Knowra is a portfolio project in development. On a small test of 44 questions over
            invented documents, every answer cited the right passage. Real documents are harder.
          </Fact>
        </dl>
      </section>
    </>
  )
}

function Start() {
  const { data: user } = useCurrentUser()
  if (user === undefined) return <div className="mt-8 h-11" />
  return (
    <div className="mt-8 flex flex-wrap items-center gap-4">
      {user ? (
        <Link to="/dashboard" className={buttonClass('primary')}>
          Open your dashboard
        </Link>
      ) : (
        <Link to="/signup" className={buttonClass('primary')}>
          Try it with a document
        </Link>
      )}
    </div>
  )
}

function Step({ number, title, children }: { number: number; title: string; children: ReactNode }) {
  return (
    <li>
      <h3 className="text-xl font-bold">
        <span aria-hidden className="mr-2 text-link">
          {number}
        </span>
        {title}
      </h3>
      <p className="mt-2 max-w-[34rem] leading-relaxed text-muted">{children}</p>
    </li>
  )
}

function Fact({ term, children }: { term: string; children: ReactNode }) {
  return (
    <div className="grid gap-x-10 gap-y-1 py-4 sm:grid-cols-[12rem_minmax(0,40rem)]">
      <dt className="font-bold">{term}</dt>
      <dd>{children}</dd>
    </div>
  )
}

function SourceExample() {
  return (
    <figure className="min-w-0">
      <div className="border border-line bg-sheet p-6 sm:p-8">
        <p className="text-sm text-muted">Question</p>
        <p className="mt-1 text-lg font-semibold">How long do customers have to return an item?</p>
        <p className="mt-5 text-sm text-muted">Answer</p>
        <p className="mt-1 text-lg">Customers have 30 days from delivery, with proof of purchase.</p>
      </div>
      <div className="ml-5 border border-t-0 border-line bg-sheet p-6 sm:ml-12 sm:p-8">
        <p className="flex flex-wrap justify-between gap-x-4 text-sm text-muted">
          <span>Returns policy.pdf</span>
          <span>Page 4</span>
        </p>
        <blockquote className="mt-4 leading-loose">
          Refunds are issued to the original payment method.{' '}
          <mark className="bg-evidence box-decoration-clone px-1 py-0.5 text-ink">
            Items may be returned within 30 days of delivery when accompanied by proof of purchase.
          </mark>{' '}
          Opened software cannot be returned.
        </blockquote>
      </div>
      <figcaption className="mt-3 text-sm text-muted">
        Illustration using a made-up document.
      </figcaption>
    </figure>
  )
}
