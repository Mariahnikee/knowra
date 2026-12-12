import { Link } from 'react-router'

export function NotFoundPage() {
  return (
    <section className="py-24">
      <title>Page not found | Knowra</title>
      <h1 className="text-4xl font-bold tracking-tight">Page not found</h1>
      <p className="mt-4 text-lg text-muted">This address doesn’t match a page in Knowra.</p>
      <Link to="/" className="mt-6 inline-block py-2 font-semibold text-link underline underline-offset-4">
        Go to the home page
      </Link>
    </section>
  )
}
