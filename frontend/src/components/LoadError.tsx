import { Button } from './Button'

interface LoadErrorProps {
  error: Error
  onRetry: () => void
  retrying: boolean
}

export function LoadError({ error, onRetry, retrying }: LoadErrorProps) {
  return (
    <div role="alert" className="py-16">
      <p className="text-lg font-semibold">This couldn’t be loaded</p>
      <p className="mt-1 text-muted">{error.message}</p>
      <Button variant="secondary" className="mt-5" onClick={onRetry} disabled={retrying}>
        {retrying ? 'Trying…' : 'Try again'}
      </Button>
    </div>
  )
}
