import { renderHook, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../services/api'
import { useRequest } from '../state/hooks'

describe('useRequest', () => {
  it('does nothing while the key is null', () => {
    const run = vi.fn()
    const { result } = renderHook(() => useRequest<string>(null, run))
    expect(run).not.toHaveBeenCalled()
    expect(result.current).toEqual({ data: null, error: null, loading: false })
  })

  it('is loading until the request for the current key settles', async () => {
    const run = vi.fn().mockResolvedValue('route-1')
    const { result } = renderHook(() => useRequest<string>('a', run))
    expect(result.current.loading).toBe(true)
    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(result.current.data).toBe('route-1')
  })

  it('reports API errors in plain language and clears stale data', async () => {
    const run = vi.fn().mockRejectedValue(new ApiError(422, 'OUTSIDE_NETWORK', 'The start point is more than 400 m from any mapped road.'))
    const { result } = renderHook(() => useRequest<string>('a', run))
    await waitFor(() => expect(result.current.error).toMatch(/400 m/))
    expect(result.current.data).toBeNull()
  })

  it('aborts the previous request when the key changes', async () => {
    const signals: AbortSignal[] = []
    const run = vi.fn((signal: AbortSignal) => {
      signals.push(signal)
      return new Promise<string>((resolve) => setTimeout(() => resolve(`done-${signals.length}`), 20))
    })
    const { result, rerender } = renderHook(({ k }) => useRequest<string>(k, run), { initialProps: { k: 'first' } })
    await waitFor(() => expect(run).toHaveBeenCalledTimes(1))
    rerender({ k: 'second' })
    await waitFor(() => expect(result.current.loading).toBe(false))
    expect(signals[0].aborted).toBe(true)
    expect(result.current.data).toBe('done-2')
  })
})
