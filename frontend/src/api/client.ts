export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string | null

  constructor(status: number, code: string, message: string, requestId: string | null) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.requestId = requestId
  }
}

interface ErrorBody {
  error: { code: string; message: string; request_id: string | null }
}

function isErrorBody(body: unknown): body is ErrorBody {
  if (typeof body !== 'object' || body === null || !('error' in body)) return false
  const { error } = body
  return typeof error === 'object' && error !== null && 'code' in error && 'message' in error
}

/** Call the Knowra API. Every failure, including a lost connection, rejects with ApiError. */
export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`/api${path}`, { credentials: 'same-origin', ...init })
  } catch (cause) {
    if (init?.signal?.aborted) throw cause
    throw new ApiError(0, 'network_error', 'Knowra could not be reached. Check your connection.', null)
  }

  const body: unknown = await response.json().catch(() => null)
  if (response.ok && body !== null) return body as T
  if (isErrorBody(body)) {
    const { code, message, request_id } = body.error
    throw new ApiError(response.status, code, message, request_id)
  }
  throw new ApiError(
    response.status,
    'unexpected_response',
    'Knowra sent an unexpected response. Please try again.',
    response.headers.get('X-Request-ID'),
  )
}
