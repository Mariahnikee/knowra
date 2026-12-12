export function ErrorPage() {
  return (
    <main className="mx-auto max-w-6xl px-5 py-24">
      <title>Something went wrong | Knowra</title>
      <h1 className="text-4xl font-bold tracking-tight">This page couldn’t be shown</h1>
      <p className="mt-4 text-lg text-muted">Something went wrong while loading it.</p>
      <button
        type="button"
        onClick={() => window.location.reload()}
        className="mt-6 min-h-11 cursor-pointer font-semibold text-link underline underline-offset-4"
      >
        Reload the page
      </button>
    </main>
  )
}
