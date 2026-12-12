import { expect, test, vi } from 'vitest'
import { apiRequest } from './client'

function stubFetch(response: Response) {
  const fetchMock = vi.fn<typeof fetch>().mockResolvedValue(response)
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

test('returns the parsed body and calls the API path', async () => {
  const fetchMock = stubFetch(Response.json({ status: 'ready' }))
  await expect(apiRequest('/health/ready')).resolves.toEqual({ status: 'ready' })
  expect(fetchMock.mock.calls[0]?.[0]).toBe('/api/health/ready')
})

test('turns an API error into an ApiError with its request ID', async () => {
  stubFetch(
    Response.json(
      { error: { code: 'not_found', message: 'Not Found', request_id: 'abc' } },
      { status: 404 },
    ),
  )
  await expect(apiRequest('/missing')).rejects.toMatchObject({
    status: 404,
    code: 'not_found',
    requestId: 'abc',
  })
})

test('handles a proxy error page that is not JSON', async () => {
  stubFetch(new Response('<html>Bad gateway</html>', { status: 502 }))
  await expect(apiRequest('/health/ready')).rejects.toMatchObject({
    status: 502,
    code: 'unexpected_response',
  })
})

test('reports a lost connection', async () => {
  vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')))
  await expect(apiRequest('/health/ready')).rejects.toMatchObject({ code: 'network_error' })
})
