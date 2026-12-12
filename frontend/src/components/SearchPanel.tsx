import { Link } from 'react-router'
import { useSearch } from '../api/search'
import { Button } from './Button'
import { FormError } from './FormError'
import { formatCount, formatPages } from './format'

export function SearchPanel({ kbId }: { kbId: string }) {
  const search = useSearch(kbId)
  const results = search.data?.results

  return (
    <section>
      <h2 className="text-xl font-bold">
        <label htmlFor="search-query">Search these documents</label>
      </h2>
      <form
        role="search"
        className="mt-3 flex flex-wrap gap-3"
        onSubmit={(event) => {
          event.preventDefault()
          const query = String(new FormData(event.currentTarget).get('query') ?? '').trim()
          if (query) search.mutate(query)
        }}
      >
        <input
          id="search-query"
          name="query"
          required
          maxLength={1000}
          autoComplete="off"
          aria-describedby="search-hint"
          className="min-h-11 min-w-0 flex-[1_1_18rem] rounded-[3px] border border-muted/60 bg-sheet px-3"
        />
        <Button type="submit" disabled={search.isPending}>
          {search.isPending ? 'Searching…' : 'Search'}
        </Button>
      </form>
      <p id="search-hint" className="mt-2 text-sm text-muted">
        Describe what you need in your own words. Passages are matched by meaning.
      </p>

      <div className="mt-4">
        <FormError error={search.error} />
      </div>
      <p role="status" className={results ? 'mt-4 font-semibold wrap-anywhere' : ''}>
        {results &&
          (results.length === 0
            ? `Nothing in these documents matches “${search.data?.query}”.`
            : `${formatCount(results.length, 'passage')} for “${search.data?.query}”, best match first`)}
      </p>
      {results && results.length > 0 && (
        <ol className="mt-3 divide-y divide-line border border-line bg-sheet">
          {results.map((result) => (
            <li key={`${result.document_id}-${result.position}`} className="px-5 py-5 sm:px-7">
              <Link
                to={`/documents/${result.document_id}?passage=${result.position + 1}`}
                className="inline-block py-1 font-semibold text-link underline underline-offset-4 wrap-anywhere"
              >
                {[result.filename, formatPages(result), result.heading].filter(Boolean).join(', ')}
              </Link>
              <p className="mt-1 line-clamp-6 leading-relaxed whitespace-pre-line wrap-anywhere">
                {result.text}
              </p>
            </li>
          ))}
        </ol>
      )}
    </section>
  )
}
