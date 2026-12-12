import { useReadiness } from '../api/health'

export function SystemStatus() {
  const { isPending, isError, error, isFetching, refetch } = useReadiness()

  return (
    <div className="flex min-h-11 flex-wrap items-center gap-x-4 gap-y-1 text-sm">
      <p role="status">
        {isPending && <span className="text-muted">Checking the service…</span>}
        {!isPending && isError && <span className="text-danger">Service unavailable. {error.message}</span>}
        {!isPending && !isError && <span className="text-ok">API, database and vector search are running</span>}
      </p>
      {isError && (
        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="min-h-11 cursor-pointer px-1 font-semibold text-link underline underline-offset-4 disabled:cursor-default disabled:opacity-60"
        >
          {isFetching ? 'Checking…' : 'Check again'}
        </button>
      )}
    </div>
  )
}
