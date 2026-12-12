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
            Knowra will answer questions about your business documents and show the passage behind each
            answer. When your documents don’t cover something, it will say so.
          </p>
          <p className="mt-6 max-w-[34rem] border-t border-line pt-5">
            Knowra is in development. You can create an account and set up knowledge bases now.
            Document uploads and answers are not open yet.
          </p>
        </section>
        <SourceExample />
      </div>
    </>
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
