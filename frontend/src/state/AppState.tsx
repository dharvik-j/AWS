import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api, ApiError, loadStaticGeo, setAuthToken, type StaticGeo } from '../services/api'
import type {
  Incident,
  LatLon,
  Meta,
  RouteResult,
  Scenario,
  ShelterResult,
  SimulateResponse,
  TravelMode,
  ZonesPayload,
} from '../types/api'

export type Tab = 'overview' | 'report' | 'route' | 'shelters' | 'simulate' | 'responder'
export type PickMode = null | 'origin' | 'destination' | 'report' | 'shelters' | 'simClosure' | 'liveClosure'
export type LayerKey = 'zones' | 'roads' | 'incidents' | 'shelters' | 'routes' | 'history' | 'waterways'

export const DEFAULT_SCENARIO: Scenario = {
  rainfall: { intensityMmHr: 40, accumulated24hMm: 120 },
  incidents: { count: 6, severity: 2, status: 'VERIFIED' },
  closures: [],
  includeLive: true,
}

const POLL_MS = 30_000

interface RouteReq {
  origin: LatLon | null
  destination: LatLon | null
  mode: TravelMode
}

interface AuthInfo {
  token: string
  username: string
  expiresAt: number
}

interface AppStateValue {
  meta: Meta | null
  geo: StaticGeo | null
  bootError: string | null
  live: ZonesPayload | null
  liveError: string | null
  incidents: Incident[]
  lastUpdated: Date | null
  view: ZonesPayload | null
  isSim: boolean
  scenario: Scenario | null
  setScenario: (s: Scenario | null) => void
  sim: SimulateResponse | null
  simLoading: boolean
  simError: string | null
  routeReq: RouteReq
  setRouteReq: (r: RouteReq) => void
  routeResult: RouteResult | null
  routeLoading: boolean
  routeError: string | null
  selectedRoute: string
  setSelectedRoute: (id: string) => void
  sheltersFrom: LatLon | null
  setSheltersFrom: (p: LatLon | null) => void
  stepFree: boolean
  setStepFree: (v: boolean) => void
  shelterResult: ShelterResult | null
  sheltersLoading: boolean
  sheltersError: string | null
  selectedZoneId: string | null
  setSelectedZoneId: (id: string | null) => void
  focus: { lat: number; lon: number; zoom?: number; key: number } | null
  flyTo: (lat: number, lon: number, zoom?: number) => void
  pickMode: PickMode
  setPickMode: (m: PickMode) => void
  reportLocation: LatLon | null
  setReportLocation: (p: LatLon | null) => void
  highlightIncident: string | null
  setHighlightIncident: (id: string | null) => void
  tab: Tab
  setTab: (t: Tab) => void
  layers: Record<LayerKey, boolean>
  toggleLayer: (k: LayerKey) => void
  auth: AuthInfo | null
  login: (u: string, p: string) => Promise<void>
  logout: () => void
  refreshLive: () => void
  handleMapClick: (p: LatLon) => void
  handleRoadClick: (segmentId: number) => void
  notice: string | null
  setNotice: (n: string | null) => void
}

const Ctx = createContext<AppStateValue | null>(null)

export function useApp(): AppStateValue {
  const v = useContext(Ctx)
  if (!v) throw new Error('useApp must be used inside <AppStateProvider>')
  return v
}

function message(err: unknown): string {
  if (err instanceof ApiError) return err.message
  return (err as Error)?.message || 'Something went wrong. Please try again.'
}

const isAbort = (e: unknown) => (e as Error)?.name === 'AbortError'

function loadAuth(): AuthInfo | null {
  try {
    const raw = sessionStorage.getItem('nivara-auth')
    if (!raw) return null
    const a = JSON.parse(raw) as AuthInfo
    if (a.expiresAt * 1000 < Date.now()) return null
    setAuthToken(a.token)
    return a
  } catch {
    return null
  }
}

export function AppStateProvider({ children }: { children: ReactNode }) {
  const [meta, setMeta] = useState<Meta | null>(null)
  const [geo, setGeo] = useState<StaticGeo | null>(null)
  const [bootError, setBootError] = useState<string | null>(null)
  const [live, setLive] = useState<ZonesPayload | null>(null)
  const [liveError, setLiveError] = useState<string | null>(null)
  const [incidents, setIncidents] = useState<Incident[]>([])
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const [liveVersion, setLiveVersion] = useState(0)

  const [scenario, setScenario] = useState<Scenario | null>(null)
  const [sim, setSim] = useState<SimulateResponse | null>(null)
  const [simLoading, setSimLoading] = useState(false)
  const [simError, setSimError] = useState<string | null>(null)

  const [routeReq, setRouteReq] = useState<RouteReq>({ origin: null, destination: null, mode: 'walk' })
  const [liveRoute, setLiveRoute] = useState<RouteResult | null>(null)
  const [routeLoading, setRouteLoading] = useState(false)
  const [routeError, setRouteError] = useState<string | null>(null)
  const [selectedRoute, setSelectedRoute] = useState('B')

  const [sheltersFrom, setSheltersFrom] = useState<LatLon | null>(null)
  const [stepFree, setStepFree] = useState(false)
  const [liveShelters, setLiveShelters] = useState<ShelterResult | null>(null)
  const [sheltersLoading, setSheltersLoading] = useState(false)
  const [sheltersError, setSheltersError] = useState<string | null>(null)

  const [selectedZoneId, setSelectedZoneId] = useState<string | null>(null)
  const [focus, setFocus] = useState<AppStateValue['focus']>(null)
  const [pickMode, setPickMode] = useState<PickMode>(null)
  const [reportLocation, setReportLocation] = useState<LatLon | null>(null)
  const [highlightIncident, setHighlightIncident] = useState<string | null>(null)
  const [tab, setTab] = useState<Tab>('overview')
  const [layers, setLayers] = useState<Record<LayerKey, boolean>>({
    zones: true, roads: true, incidents: true, shelters: true, routes: true, history: true, waterways: true,
  })
  const [auth, setAuth] = useState<AuthInfo | null>(loadAuth)
  const [notice, setNotice] = useState<string | null>(null)

  // ---- boot: metadata + static geography
  useEffect(() => {
    Promise.all([api.meta(), loadStaticGeo()])
      .then(([m, g]) => {
        setMeta(m)
        setGeo(g)
      })
      .catch((e) => setBootError(message(e)))
  }, [])

  // ---- live polling
  useEffect(() => {
    let cancelled = false
    const ctrl = new AbortController()
    const tick = async () => {
      if (document.hidden) return
      try {
        const [z, inc] = await Promise.all([api.zones(ctrl.signal), api.incidents(ctrl.signal)])
        if (cancelled) return
        setLive(z)
        setIncidents(inc.incidents)
        setLiveError(null)
        setLastUpdated(new Date())
      } catch (e) {
        if (!cancelled && !isAbort(e)) setLiveError(message(e))
      }
    }
    tick()
    const id = window.setInterval(tick, POLL_MS)
    return () => {
      cancelled = true
      ctrl.abort()
      window.clearInterval(id)
    }
  }, [liveVersion])

  const refreshLive = useCallback(() => setLiveVersion((v) => v + 1), [])

  // ---- simulation: one call recomputes zones, roads, route and shelters together
  useEffect(() => {
    if (!scenario) {
      setSim(null)
      setSimError(null)
      return
    }
    const ctrl = new AbortController()
    const timer = window.setTimeout(async () => {
      setSimLoading(true)
      try {
        const opts: Parameters<typeof api.simulate>[1] = {}
        if (routeReq.origin && routeReq.destination)
          opts.route = { origin: routeReq.origin, destination: routeReq.destination, mode: routeReq.mode }
        if (sheltersFrom) opts.sheltersFrom = sheltersFrom
        const res = await api.simulate(scenario, opts, ctrl.signal)
        setSim(res)
        setSimError(null)
      } catch (e) {
        if (!isAbort(e)) setSimError(message(e))
      } finally {
        if (!ctrl.signal.aborted) setSimLoading(false)
      }
    }, 300)
    return () => {
      ctrl.abort()
      window.clearTimeout(timer)
    }
  }, [scenario, routeReq, sheltersFrom, liveVersion])

  // ---- live route
  useEffect(() => {
    if (scenario || !routeReq.origin || !routeReq.destination) return
    const ctrl = new AbortController()
    setRouteLoading(true)
    api
      .route(routeReq.origin, routeReq.destination, routeReq.mode, ctrl.signal)
      .then((r) => {
        setLiveRoute(r)
        setRouteError(null)
      })
      .catch((e) => {
        if (!isAbort(e)) {
          setLiveRoute(null)
          setRouteError(message(e))
        }
      })
      .finally(() => !ctrl.signal.aborted && setRouteLoading(false))
    return () => ctrl.abort()
  }, [scenario, routeReq, liveVersion])

  // ---- live shelters
  useEffect(() => {
    if (scenario || !sheltersFrom) return
    const ctrl = new AbortController()
    setSheltersLoading(true)
    api
      .shelters(sheltersFrom, routeReq.mode, stepFree, ctrl.signal)
      .then((r) => {
        setLiveShelters(r)
        setSheltersError(null)
      })
      .catch((e) => {
        if (!isAbort(e)) {
          setLiveShelters(null)
          setSheltersError(message(e))
        }
      })
      .finally(() => !ctrl.signal.aborted && setSheltersLoading(false))
    return () => ctrl.abort()
  }, [scenario, sheltersFrom, stepFree, routeReq.mode, liveVersion])

  const isSim = scenario !== null
  const view = isSim ? (sim ?? null) : live
  const simRouteErr = sim?.route?.error?.message ?? null
  const routeResult = isSim ? (sim?.route && !sim.route.error ? sim.route : null) : liveRoute
  const shelterResult = isSim ? (sim?.shelters && !sim.shelters.error ? sim.shelters : null) : liveShelters

  // keep the selected route valid
  useEffect(() => {
    if (routeResult && !routeResult.routes.some((r) => r.id === selectedRoute)) setSelectedRoute('B')
  }, [routeResult, selectedRoute])

  const flyTo = useCallback((lat: number, lon: number, zoom?: number) => {
    setFocus({ lat, lon, zoom, key: Date.now() })
  }, [])

  const toggleLayer = useCallback((k: LayerKey) => setLayers((l) => ({ ...l, [k]: !l[k] })), [])

  const login = useCallback(async (u: string, p: string) => {
    const res = await api.login(u, p)
    const info = { token: res.token, username: res.username, expiresAt: res.expiresAt }
    setAuthToken(res.token)
    sessionStorage.setItem('nivara-auth', JSON.stringify(info))
    setAuth(info)
  }, [])

  const logout = useCallback(() => {
    setAuthToken(null)
    sessionStorage.removeItem('nivara-auth')
    setAuth(null)
    setPickMode((m) => (m === 'liveClosure' ? null : m))
  }, [])

  const routeReqRef = useRef(routeReq)
  useEffect(() => {
    routeReqRef.current = routeReq
  }, [routeReq])

  const handleMapClick = useCallback(
    (p: LatLon) => {
      const rr = routeReqRef.current
      switch (pickMode) {
        case 'origin':
          setRouteReq({ ...rr, origin: p })
          setPickMode(rr.destination ? null : 'destination')
          break
        case 'destination':
          setRouteReq({ ...rr, destination: p })
          setPickMode(null)
          break
        case 'report':
          setReportLocation(p)
          setPickMode(null)
          break
        case 'shelters':
          setSheltersFrom(p)
          setPickMode(null)
          break
        default:
          break
      }
    },
    [pickMode],
  )

  const handleRoadClick = useCallback(
    (segmentId: number) => {
      if (pickMode === 'simClosure') {
        setScenario((s) => {
          const base = s ?? DEFAULT_SCENARIO
          const has = base.closures.includes(segmentId)
          return { ...base, closures: has ? base.closures.filter((c) => c !== segmentId) : [...base.closures, segmentId] }
        })
      } else if (pickMode === 'liveClosure' && auth) {
        api
          .addClosure(segmentId, 'Closed by responder')
          .then(() => {
            setNotice('Road closed. Routes now avoid it for everyone.')
            refreshLive()
          })
          .catch((e) => setNotice(message(e)))
      }
    },
    [pickMode, auth, refreshLive],
  )

  const value = useMemo<AppStateValue>(
    () => ({
      meta, geo, bootError, live, liveError, incidents, lastUpdated, view, isSim,
      scenario, setScenario, sim, simLoading, simError,
      routeReq, setRouteReq, routeResult, routeLoading: isSim ? simLoading : routeLoading,
      routeError: isSim ? simRouteErr : routeError, selectedRoute, setSelectedRoute,
      sheltersFrom, setSheltersFrom, stepFree, setStepFree, shelterResult,
      sheltersLoading: isSim ? simLoading : sheltersLoading,
      sheltersError: isSim ? (sim?.shelters?.error?.message ?? null) : sheltersError,
      selectedZoneId, setSelectedZoneId, focus, flyTo, pickMode, setPickMode,
      reportLocation, setReportLocation, highlightIncident, setHighlightIncident,
      tab, setTab, layers, toggleLayer, auth, login, logout, refreshLive,
      handleMapClick, handleRoadClick, notice, setNotice,
    }),
    [meta, geo, bootError, live, liveError, incidents, lastUpdated, view, isSim, scenario, sim, simLoading, simError,
      routeReq, routeResult, routeLoading, routeError, simRouteErr, selectedRoute, sheltersFrom, stepFree, shelterResult,
      sheltersLoading, sheltersError, selectedZoneId, focus, flyTo, pickMode, reportLocation, highlightIncident, tab,
      layers, toggleLayer, auth, login, logout, refreshLive, handleMapClick, handleRoadClick, notice],
  )

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
