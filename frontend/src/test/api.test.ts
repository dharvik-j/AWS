import { afterEach, describe, expect, it, vi } from 'vitest'
import { api, ApiError, request } from '../services/api'

afterEach(() => vi.restoreAllMocks())

describe('api client', () => {
  it('parses the backend error envelope into ApiError', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValue(
      new Response(
        JSON.stringify({ error: { code: 'VALIDATION_ERROR', message: 'Request failed validation.', details: [{ field: 'severity', issue: 'is required' }] } }),
        { status: 400 },
      ),
    )
    const err = (await request('POST', '/api/v1/incidents', {}).catch((e: unknown) => e)) as ApiError
    expect(err).toBeInstanceOf(ApiError)
    expect(err.status).toBe(400)
    expect(err.code).toBe('VALIDATION_ERROR')
    expect(err.details[0].field).toBe('severity')
  })

  it('turns network failures into a readable NETWORK error', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    const err = (await api.health().catch((e: unknown) => e)) as ApiError
    expect(err).toBeInstanceOf(ApiError)
    expect(err.code).toBe('NETWORK')
  })

  it('sends JSON bodies to the incidents endpoint', async () => {
    const spy = vi.spyOn(globalThis, 'fetch').mockResolvedValue(new Response(JSON.stringify({ id: 'x' }), { status: 201 }))
    await api.createIncident({ lat: 19.04, lon: 72.86, severity: 2, category: 'WATERLOGGING', description: '' })
    const [url, init] = spy.mock.calls[0]
    expect(String(url)).toMatch(/\/api\/v1\/incidents$/)
    expect(init?.method).toBe('POST')
    expect(JSON.parse(String(init?.body)).severity).toBe(2)
  })
})
