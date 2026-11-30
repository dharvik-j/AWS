/* Data hooks behind AppStateProvider. Each owns one source of data and its loading/error state. */
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { api, ApiError, loadStaticGeo, setAuthToken, type StaticGeo } from '../services/api'
import type { Incident, Meta, ZonesPayload } from '../types/api'
import type { AuthInfo } from './types'

const POLL_MS = 30_000
const AUTH_KEY = 'nivara-auth'

export function errorMessage(err: unknown): string {
  if (err instanceof ApiError) return err.message
  return (err as Error)?.message || 'Something went wrong. Please try again.'
}

const isAbort = (e: unknown) => (e as Error)?.name === 'AbortError'

/** A region's metadata and static geometry, loaded when the region is selected. */
export function useRegionData(region: string | null) {
  const req = useRequest<{ region: string; meta: Meta; geo: StaticGeo }>(
    region,
    async () => {
      const [meta, geo] = await Promise.all([api.meta(region!), loadStaticGeo(region!)])
      return { region: region!, meta, geo }
    },
  )
  // never show one region's data while another is selected
  const current = req.data && req.data.region === region ? req.data : null
  return { meta: current?.meta ?? null, geo: current?.geo ?? null, regionError: req.error, regionLoading: req.loading }
}

/** Live zones and reports for one region, polled every 30 s while the tab is visible. */
export function useLiveFeed(region: string | null, version: number) {
  const [feed, setFeed] = useState<{ region: string; live: ZonesPayload; incidents: Incident[]; at: Date } | null>(null)
  const [liveError, setLiveError] = useState<string | null>(null)

  useEffect(() => {
    if (!region) return
    let cancelled = false
    const ctrl = new AbortController()
    const tick = async () => {
      if (document.hidden) return
      try {
        const [z, inc] = await Promise.all([api.zones(region, ctrl.signal), api.incidents(region, ctrl.signal)])
        if (cancelled) return
        setFeed({ region, live: z, incidents: inc.incidents, at: new Date() })
        setLiveError(null)
      } catch (e) {
        if (!cancelled && !isAbort(e)) setLiveError(errorMessage(e))
      }
    }
    tick()
    const id = window.setInterval(tick, POLL_MS)
    return () => {
      cancelled = true
      ctrl.abort()
      window.clearInterval(id)
    }
  }, [region, version])

  const current = feed && feed.region === region ? feed : null
  return { live: current?.live ?? null, liveError, incidents: current?.incidents ?? [], lastUpdated: current?.at ?? null }
}

interface Settled<T> {
  key: string
  data: T | null
  error: string | null
}

/**
 * One abortable request per distinct `key` (null = don't request). `loading` is derived —
 * true while the latest key hasn't settled — and the last good result stays visible meanwhile.
 */
export function useRequest<T>(key: string | null, run: (signal: AbortSignal) => Promise<T>, debounceMs = 0) {
  const [settled, setSettled] = useState<Settled<T>>({ key: '', data: null, error: null })
  const runRef = useRef(run)
  useLayoutEffect(() => {
    runRef.current = run
  })

  useEffect(() => {
    if (key === null) return
    const ctrl = new AbortController()
    const timer = window.setTimeout(() => {
      runRef.current(ctrl.signal)
        .then((data) => setSettled({ key, data, error: null }))
        .catch((e) => {
          if (!isAbort(e)) setSettled({ key, data: null, error: errorMessage(e) })
        })
    }, debounceMs)
    return () => {
      ctrl.abort()
      window.clearTimeout(timer)
    }
  }, [key, debounceMs])

  const current = key !== null && settled.key === key
  return {
    data: settled.data,
    error: current ? settled.error : null,
    loading: key !== null && !current,
  }
}

function loadAuth(): AuthInfo | null {
  try {
    const raw = sessionStorage.getItem(AUTH_KEY)
    if (!raw) return null
    const a = JSON.parse(raw) as AuthInfo
    if (a.expiresAt * 1000 < Date.now()) return null
    setAuthToken(a.token)
    return a
  } catch {
    return null
  }
}

/** Responder session, kept in sessionStorage so it ends when the browser tab closes. */
export function useResponderAuth() {
  const [auth, setAuth] = useState<AuthInfo | null>(loadAuth)

  const login = useCallback(async (username: string, password: string) => {
    const res = await api.login(username, password)
    const info = { token: res.token, username: res.username, expiresAt: res.expiresAt }
    setAuthToken(res.token)
    sessionStorage.setItem(AUTH_KEY, JSON.stringify(info))
    setAuth(info)
  }, [])

  const logout = useCallback(() => {
    setAuthToken(null)
    sessionStorage.removeItem(AUTH_KEY)
    setAuth(null)
  }, [])

  return { auth, login, logout }
}
