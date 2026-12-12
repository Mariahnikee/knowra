import { vi } from 'vitest'

type Reply = { status: number; body?: unknown }
type Handler = (body: Record<string, string>) => Reply

export const user = { id: 'u1', name: 'Ada', email: 'ada@example.com' }

export function failure(status: number, code: string, message: string, fields: string[] = []) {
  const details = fields.map((field) => ({ field: `body.${field}`, message: 'invalid' }))
  return { status, body: { error: { code, message, request_id: 'r1', details } } }
}

export const notAuthenticated = failure(401, 'not_authenticated', 'Please log in to continue.')

/** A form arrives as the names of its files. */
function readBody(body: BodyInit | null | undefined): Record<string, string> {
  if (body instanceof FormData) return { file: (body.get('file') as File).name }
  return body ? JSON.parse(String(body)) : {}
}

/** Replace fetch with handlers keyed by "METHOD /path". An unexpected request fails the test. */
export function fakeApi(handlers: Record<string, Handler>) {
  const all: Record<string, Handler> = {
    'GET /health/ready': () => ({ status: 200, body: { status: 'ready' } }),
    'GET /auth/me': () => notAuthenticated,
    ...handlers,
  }
  const calls: string[] = []
  vi.stubGlobal('fetch', (url: string, init: RequestInit = {}) => {
    const key = `${init.method ?? 'GET'} ${url.replace('/api', '')}`
    calls.push(key)
    const handler = all[key]
    if (!handler) throw new Error(`Unexpected request: ${key}`)
    const { status, body } = handler(readBody(init.body))
    return Promise.resolve(
      status === 204 ? new Response(null, { status }) : Response.json(body, { status }),
    )
  })
  return calls
}
