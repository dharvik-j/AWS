import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { api } from '../services/api'
import type { LatLon, LocationResult, NationalCoverage, RouteResult, Scenario, ShelterResult, SimulateResponse } from '../types/api'
import { AppContext, type AppStateValue, type PlaceSelection } from './context'
import { errorMessage, useLiveFeed, useRegionData, useRequest, useResponderAuth } from './hooks'
import { DEFAULT_SCENARIO, type LayerKey, type MapFocus, type PickMode, type RouteReq, type Tab } from './types'

const SIMULATE_DEBOUNCE_MS = 300
const ALL_LAYERS: Record<LayerKey, boolean> = {
  zones: true, roads: true, incidents: true, shelters: true, routes: true, history: true, waterways: true,
}

export function AppStateProvider({ children }: { children: ReactNode }) {
  // bumping liveVersion refetches everything that depends on live conditions
  const [liveVersion, setLiveVersion] = useState(0)
  const refreshLive = useCallback(() => setLiveVersion((v) => v + 1), [])

  // ---- geography: India first; a region (or a base place) is chosen by the user, or by ?region= in the URL
  const nationalReq = useRequest<NationalCoverage>('national', () => api.coverage())
  const national = nationalReq.data
  const regions = useMemo(() => national?.operational.regions ?? [], [national])
  const [regionId, setRegionId] = useState<string | null>(() => new URLSearchParams(window.location.search).get('region'))
  const [place, setPlace] = useState<PlaceSelection | null>(null)
  const region = regions.find((r) => r.id === regionId) ?? null

  const { meta, geo, regionError, regionLoading } = useRegionData(regionId)
  const bootError = nationalReq.error ?? regionError
  const { live, liveError, incidents, lastUpdated } = useLiveFeed(regionId, liveVersion)
  const { auth, login, logout: endSession } = useResponderAuth()

  const [scenario, setScenario] = useState<Scenario | null>(null)
  const [routeReq, setRouteReq] = useState<RouteReq>({ origin: null, destination: null, mode: 'walk' })
  const [chosenRoute, setSelectedRoute] = useState('B')
  const [sheltersFrom, setSheltersFrom] = useState<LatLon | null>(null)
  const [stepFree, setStepFree] = useState(false)
  const isSim = scenario !== null
  const { origin, destination, mode } = routeReq

  // In a simulation one call recomputes zones, roads, route and shelters together.
  const simulation = useRequest<SimulateResponse>(
    regionId && scenario ? JSON.stringify([regionId, scenario, routeReq, sheltersFrom, liveVersion]) : null,
    (signal) =>
      api.simulate(
        regionId!,
        scenario!,
        {
          route: origin && destination ? { origin, destination, mode } : undefined,
          sheltersFrom: sheltersFrom ?? undefined,
        },
        signal,
      ),
    SIMULATE_DEBOUNCE_MS,
  )
  const liveRoute = useRequest<RouteResult>(
    regionId && !isSim && origin && destination ? JSON.stringify([regionId, routeReq, liveVersion]) : null,
    (signal) => api.route(regionId!, origin!, destination!, mode, signal),
  )
  const liveShelters = useRequest<ShelterResult>(
    regionId && !isSim && sheltersFrom ? JSON.stringify([regionId, sheltersFrom, mode, stepFree, liveVersion]) : null,
    (signal) => api.shelters(regionId!, sheltersFrom!, mode, stepFree, signal),
  )

  const sim = isSim ? simulation.data : null
  const view = isSim ? sim : live
  const routeResult = isSim ? (sim?.route && !sim.route.error ? sim.route : null) : liveRoute.data
  const routeError = isSim ? (sim?.route?.error?.message ?? null) : liveRoute.error
  const shelterResult = isSim ? (sim?.shelters && !sim.shelters.error ? sim.shelters : null) : liveShelters.data
  const sheltersError = isSim ? (sim?.shelters?.error?.message ?? null) : liveShelters.error
  // fall back to the recommended route if the chosen option disappears after a recalculation
  const selectedRoute = routeResult?.routes.some((r) => r.id === chosenRoute) ? chosenRoute : 'B'

  const [selectedZoneId, setSelectedZoneId] = useState<string | null>(null)
  const [focus, setFocus] = useState<MapFocus | null>(null)
  const [pickMode, setPickMode] = useState<PickMode>(null)
  const [reportLocation, setReportLocation] = useState<LatLon | null>(null)
  const [highlightIncident, setHighlightIncident] = useState<string | null>(null)
  const [tab, setTab] = useState<Tab>('overview')
  const [layers, setLayers] = useState(ALL_LAYERS)
  const [notice, setNotice] = useState<string | null>(null)

  const flyTo = useCallback((lat: number, lon: number, zoom?: number) => setFocus({ lat, lon, zoom, key: Date.now() }), [])

  // Switching region clears everything that belonged to the previous one, so nothing carries across cities.
  const setRegion = useCallback(
    (id: string | null) => {
      setRegionId(id)
      setPlace(null)
      setScenario(null)
      setRouteReq((r) => ({ origin: null, destination: null, mode: r.mode }))
      setSheltersFrom(null)
      setSelectedZoneId(null)
      setReportLocation(null)
      setHighlightIncident(null)
      setPickMode(null)
      const url = new URL(window.location.href)
      if (id) url.searchParams.set('region', id)
      else url.searchParams.delete('region')
      window.history.replaceState(null, '', url)
      const r = regions.find((x) => x.id === id)
      if (r) setFocus({ lat: r.centre[0], lon: r.centre[1], bbox: r.bbox, key: Date.now() })
      else if (!id) setFocus({ lat: 21, lon: 82.75, bbox: [8, 68.5, 34, 97], key: Date.now() })
    },
    [regions],
  )

  // A place outside every operational region: base-map view with live rain and reports, no flood intelligence.
  const showPlace = useCallback(
    (name: string, state: string | null, centre: [number, number], bbox: [number, number, number, number] | null) => {
      setRegion(null)
      setPlace({ name, state, centre, coverage: null })
      setFocus({ lat: centre[0], lon: centre[1], zoom: bbox ? undefined : 11, bbox: bbox ?? undefined, key: Date.now() })
      api
        .resolve({ lat: centre[0], lon: centre[1] })
        .then((coverage) => {
          if (coverage.kind === 'region' && coverage.regionId) setRegion(coverage.regionId)
          else setPlace({ name, state, centre, coverage })
        })
        .catch(() => setPlace({ name, state, centre, coverage: null }))
    },
    [setRegion],
  )

  const selectLocation = useCallback(
    (r: LocationResult) => (r.kind === 'region' ? setRegion(r.id) : showPlace(r.name, r.state, r.centre, r.bbox)),
    [setRegion, showPlace],
  )
  const selectPoint = useCallback((p: LatLon) => showPlace('Selected point', null, [p.lat, p.lon], null), [showPlace])
  const toggleLayer = useCallback((k: LayerKey) => setLayers((l) => ({ ...l, [k]: !l[k] })), [])

  const logout = useCallback(() => {
    endSession()
    setPickMode((m) => (m === 'liveClosure' ? null : m))
  }, [endSession])

  // map clicks read the latest route request without re-binding Leaflet handlers
  const routeReqRef = useRef(routeReq)
  useEffect(() => {
    routeReqRef.current = routeReq
  }, [routeReq])

  const handleMapClick = useCallback(
    (p: LatLon) => {
      const rr = routeReqRef.current
      if (pickMode === 'origin') {
        setRouteReq({ ...rr, origin: p })
        setPickMode(rr.destination ? null : 'destination')
      } else if (pickMode === 'destination') {
        setRouteReq({ ...rr, destination: p })
        setPickMode(null)
      } else if (pickMode === 'report') {
        setReportLocation(p)
        setPickMode(null)
      } else if (pickMode === 'shelters') {
        setSheltersFrom(p)
        setPickMode(null)
      }
    },
    [pickMode],
  )

  const handleRoadClick = useCallback(
    (segmentId: number) => {
      if (pickMode === 'simClosure') {
        setScenario((s) => {
          const base = s ?? DEFAULT_SCENARIO
          const closed = base.closures.includes(segmentId)
          return { ...base, closures: closed ? base.closures.filter((c) => c !== segmentId) : [...base.closures, segmentId] }
        })
      } else if (pickMode === 'liveClosure' && auth) {
        api
          .addClosure(regionId!, segmentId, 'Closed by responder')
          .then(() => {
            setNotice('Road closed. Routes now avoid it for everyone.')
            refreshLive()
          })
          .catch((e) => setNotice(errorMessage(e)))
      }
    },
    [pickMode, auth, refreshLive, regionId],
  )

  const value = useMemo<AppStateValue>(
    () => ({
      national, regions, regionId, region, regionLoading, setRegion, place, selectLocation, selectPoint,
      meta, geo, bootError, live, liveError, incidents, lastUpdated, view, refreshLive,
      isSim, scenario, setScenario, sim, simLoading: simulation.loading, simError: simulation.error,
      routeReq, setRouteReq, routeResult, routeLoading: isSim ? simulation.loading : liveRoute.loading, routeError,
      selectedRoute, setSelectedRoute,
      sheltersFrom, setSheltersFrom, stepFree, setStepFree, shelterResult,
      sheltersLoading: isSim ? simulation.loading : liveShelters.loading, sheltersError,
      selectedZoneId, setSelectedZoneId, focus, flyTo, pickMode, setPickMode,
      reportLocation, setReportLocation, highlightIncident, setHighlightIncident,
      tab, setTab, layers, toggleLayer, notice, setNotice, handleMapClick, handleRoadClick,
      auth, login, logout,
    }),
    [national, regions, regionId, region, regionLoading, setRegion, place, selectLocation, selectPoint, meta, geo, bootError, live, liveError, incidents, lastUpdated, view, refreshLive, isSim, scenario, sim,
      simulation.loading, simulation.error, routeReq, routeResult, liveRoute.loading, routeError, selectedRoute,
      sheltersFrom, stepFree, shelterResult, liveShelters.loading, sheltersError, selectedZoneId, focus, flyTo, pickMode,
      reportLocation, highlightIncident, tab, layers, toggleLayer, notice, handleMapClick, handleRoadClick, auth, login,
      logout],
  )

  return <AppContext.Provider value={value}>{children}</AppContext.Provider>
}
