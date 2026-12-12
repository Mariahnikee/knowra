export function FormError({ error }: { error: Error | null }) {
  if (!error) return null
  return (
    <p role="alert" className="border-l-4 border-danger bg-danger/8 px-4 py-3 text-danger">
      {error.message}
    </p>
  )
}
