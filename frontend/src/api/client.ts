export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly requestId: string | null
  /** Names of the submitted fields that were rejected, such as "email". */
  readonly fields: readonly string[]

  constructor(
    status: number,
    code: string,
    message: string,
    requestId: string | null,
    fields: readonly string[] = [],
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.requestId = requestId
    this.fields = fields
  }
}

interface ErrorBody {
  error: {
    code: string
    message: string
    request_id: string | null
    details?: { field: string; message: string }[]
  }
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE'
  /** Sent as JSON. */
  body?: unknown
  /** Sent as a form, for file uploads. */
  form?: FormData
  signal?: AbortSignal
}

/**
 * True for the errors seen while a sleeping server starts: no connection, or a proxy that gave up
 * waiting (502, 504). The free host stops the API after a quiet spell and needs about a minute.
 */
export function isServerStarting(error: unknown): boolean {
  return error instanceof ApiError && [0, 502, 504].includes(error.status)
}

/** About 75 seconds of waiting, longer than a free server takes to start. */
export const STARTING_RETRIES = 25
export const STARTING_RETRY_MS = 3_000

function isErrorBody(body: unknown): body is ErrorBody {
  if (typeof body !== 'object' || body === null || !('error' in body)) return false
  const { error } = body
  return typeof error === 'object' && error !== null && 'code' in error && 'message' in error
}

/** Call the Knowra API. Every failure, including a lost connection, rejects with ApiError. */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body: payload, form, signal } = options
  let response: Response
  try {
    response = await fetch(`/api${path}`, {
      method,
      signal,
      credentials: 'same-origin',
      // The browser sets the Content-Type of a form itself.
      ...(form && { body: form }),
      ...(payload !== undefined && {
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      }),
    })
  } catch (cause) {
    if (signal?.aborted) throw cause
    throw new ApiError(0, 'network_error', 'Knowra could not be reached. Check your connection.', null)
  }

  if (response.status === 204) return undefined as T
  const body: unknown = await response.json().catch(() => null)
  if (response.ok && body !== null) return body as T
  if (isErrorBody(body)) {
    const { code, message, request_id, details = [] } = body.error
    const fields = details.map(({ field }) => field.replace(/^body\./, ''))
    throw new ApiError(response.status, code, message, request_id, fields)
  }
  throw new ApiError(
    response.status,
    'unexpected_response',
    'Knowra sent an unexpected response. Please try again.',
    response.headers.get('X-Request-ID'),
  )
}
